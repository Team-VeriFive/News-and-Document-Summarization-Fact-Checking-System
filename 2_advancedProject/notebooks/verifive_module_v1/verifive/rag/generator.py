"""GPU 측정·RAGGenerator. 노트북 CELL 19.

RAGGenerator는 vLLM 엔진을 한 번만 적재해 두고 RAG 답변·일반 답변·검색어 생성·판정을 모두 처리한다.
같은 엔진·같은 디코딩 설정(temperature=0.0)을 쓰므로, RAG 답변과 일반 답변의 차이는 '근거 제공 여부'에서만 생긴다.
"""
from __future__ import annotations

import threading
import time

from ..interfaces import AnswerGenerator, TextGenerator
from ..settings import GenerationConfig
from .checks import public_sources, validate_answer
from .prompts import INSUFFICIENT, PLAIN_SYSTEM_PROMPT, SYSTEM_PROMPT
from .sources import build_prompt, group_sources, normalize_chunks


def gpu_memory_used_mb():
    """nvidia-smi로 GPU 전체 메모리 사용량(MB)을 읽는다. vLLM 작업 프로세스까지 포함. 측정 불가면 None."""
    import shutil
    import subprocess
    if not shutil.which("nvidia-smi"):
        return None
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            check=True, capture_output=True, text=True, timeout=5,
        )
        return float(result.stdout.splitlines()[0].strip())
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        # 측정만 포기하고 서비스는 계속 진행
        return None


class RAGGenerator(TextGenerator, AnswerGenerator):
    """공개 인터페이스: load(), generate(messages), create_response(question, chunks), create_plain_response(question).

    config: GenerationConfig. 생략하면 기본값 (Qwen2.5-14B AWQ, revision 고정)
    backend: 시험용 대체 생성 함수. 주면 vLLM 없이 이 함수(messages -> str 또는 {"text": ...})로 답한다.
    """

    def __init__(self, config=None, backend=None):
        self.__config = config if config is not None else GenerationConfig()
        self.__backend = backend
        self.__llm = None          # vLLM 엔진 (처음에는 비어 있음 = 지연 로딩)
        self.__tokenizer = None
        self.__gpu_name = None

    def load(self):
        """vLLM 엔진과 토크나이저를 GPU에 적재한다. 이미 적재했거나 시험용 backend를 쓰면 아무것도 하지 않는다."""
        if self.__backend is not None or self.__llm is not None:
            return
        import torch
        from vllm import LLM
        # AWQ 양자화 모델은 CUDA GPU가 있어야 실행된다
        if not torch.cuda.is_available():
            raise RuntimeError("vLLM AWQ 실행에는 CUDA GPU가 필요합니다.")
        config = self.__config
        self.__llm = LLM(
            model=config.model_name, revision=config.revision, tokenizer_revision=config.revision,   # 모델·토크나이저 버전 고정
            quantization="awq", tensor_parallel_size=1, max_model_len=config.max_model_len,
            gpu_memory_utilization=config.gpu_memory_utilization,   # 나머지 GPU 메모리는 임베딩 모델 등에 남김
            enforce_eager=True,             # CUDA 그래프를 쓰지 않음: 적재가 빠르고 메모리를 덜 씀
        )
        self.__tokenizer = self.__llm.get_tokenizer()          # 채팅 템플릿 적용과 토큰 수 계산에 사용
        self.__gpu_name = torch.cuda.get_device_name(0)

    def generate(self, messages):
        """채팅 메시지 → (답변 텍스트, 생성 측정값). 토큰·시간·GPU 메모리·종료 이유를 같은 방식으로 기록한다."""
        config = self.__config
        started = time.perf_counter()
        if self.__backend is not None:
            # [시험 경로] 대체 함수로 답변을 받는다
            result = self.__backend(messages)
            text = result["text"].strip() if isinstance(result, dict) else str(result).strip()
            metrics = {"input_tokens": None, "output_tokens": None, "finish_reason": "test"}
        else:
            from vllm import SamplingParams
            self.load()    # 아직 적재 전이면 여기서 적재 (첫 호출이 오래 걸리는 이유)
            prompt = self.__tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            input_count = len(self.__tokenizer.encode(prompt, add_special_tokens=False))
            # 입력 + 답변 예약분이 모델 최대 길이를 넘으면 생성 전에 막는다
            if input_count + config.max_new_tokens > config.max_model_len:
                raise ValueError(f"입력 {input_count} + 출력 예약 {config.max_new_tokens}가 {config.max_model_len}을 초과합니다.")
            # nvidia-smi를 짧은 간격으로 읽어 별도 vLLM 프로세스가 쓰는 메모리도 측정한다.
            memory_before = gpu_memory_used_mb()
            memory_samples, stop_sampling = [], threading.Event()

            def sample_gpu_memory():
                # 생성이 끝날 때까지 0.25초마다 GPU 메모리를 읽는다 (최대 사용량을 잡기 위함)
                while not stop_sampling.is_set():
                    value = gpu_memory_used_mb()
                    if value is not None:
                        memory_samples.append(value)
                    stop_sampling.wait(0.25)

            sampler = threading.Thread(target=sample_gpu_memory, daemon=True)
            sampler.start()
            try:
                # temperature=0.0: 결정적 생성 (같은 입력 → 같은 출력)
                output = self.__llm.generate([prompt], SamplingParams(temperature=0.0, max_tokens=config.max_new_tokens))[0]
            finally:
                stop_sampling.set()
                sampler.join()
            completion = output.outputs[0]
            text = completion.text.strip()
            memory_after = gpu_memory_used_mb()
            peaks = memory_samples + [value for value in (memory_before, memory_after) if value is not None]
            metrics = {
                "input_tokens": input_count,
                "output_tokens": len(getattr(completion, "token_ids", []) or []),
                "finish_reason": getattr(completion, "finish_reason", None),      # "stop" 또는 "length"(잘림)
                "gpu_total_memory_before_mb": memory_before,
                "gpu_total_memory_peak_mb": max(peaks) if peaks else None,
                "gpu_total_memory_after_mb": memory_after,
                "gpu_memory_scope": "whole_device_nvidia_smi_250ms_sampling",
            }
        if not text:
            raise RuntimeError("생성 모델이 빈 답변을 반환했습니다.")
        return text, {
            **metrics, "generation_time_ms": round((time.perf_counter() - started) * 1000, 2),
            "generation_call_count": 1, "model": config.model_name, "revision": config.revision,
            "gpu": self.__gpu_name, "max_new_tokens": config.max_new_tokens,
            "truncated": metrics["finish_reason"] == "length",     # 길이 제한으로 답변이 잘렸는지
        }

    def create_response(self, question, retrieved_chunks):
        """검색 근거가 없으면 모델을 호출하지 않고, 있으면 한 번에 종합 답변한다.
        '근거'는 인용 가능한 기사만 센다. 검증 대상 기사만 있으면 근거 부족으로 처리한다."""
        if not isinstance(question, str) or not question.strip():
            raise ValueError("질문은 비어 있지 않은 문자열이어야 합니다.")
        chunks = normalize_chunks(retrieved_chunks)
        sources = group_sources(chunks, self.__config.citable_source_types)
        citable = [s for s in sources if s["number"] is not None]   # [근거 N] 번호가 있는 기사
        target = [s for s in sources if s["number"] is None]        # 검증 대상 기사(인용 불가)
        if not citable:
            # 인용할 근거가 하나도 없으면 모델을 호출하지 않고 곧바로 '근거 부족' 응답 (GPU 시간 절약)
            return {
                "question": question.strip(), "answer": INSUFFICIENT, "sources": [],
                "target_articles": public_sources(target),
                "insufficient_evidence": True, "generation": None,
                "validation": {"auto_checks_ok": True, "errors": [], "checked_lines": 0},
                "fact_review": "pending_fact_review",     # 사람의 사실 검토가 필요하다는 표시
            }
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_prompt(question, sources)},
        ]
        answer, generation = self.generate(messages)
        # 인용 번호 N이 목록의 (N-1)번째와 맞도록 번호가 있는 기사만 넘긴다.
        validation = validate_answer(answer, citable)
        if generation["truncated"]:
            validation["errors"].append("출력 토큰 한계로 답변이 잘렸습니다.")
            validation["auto_checks_ok"] = False
        return {
            "question": question.strip(), "answer": answer, "sources": public_sources(citable),
            "target_articles": public_sources(target),
            "insufficient_evidence": answer == INSUFFICIENT, "generation": generation,
            "validation": validation, "fact_review": "pending_fact_review",
        }

    def create_plain_response(self, question):
        """같은 모델·디코딩의 근거 없는 기준선 답변 (근거 제공 효과 비교용)."""
        if not isinstance(question, str) or not question.strip():
            raise ValueError("질문은 비어 있지 않은 문자열이어야 합니다.")
        answer, generation = self.generate([
            {"role": "system", "content": PLAIN_SYSTEM_PROMPT},
            {"role": "user", "content": question.strip()},
        ])
        return {
            "question": question.strip(), "answer": answer, "sources": [],
            "generation": generation, "fact_review": "pending_fact_review",
        }
