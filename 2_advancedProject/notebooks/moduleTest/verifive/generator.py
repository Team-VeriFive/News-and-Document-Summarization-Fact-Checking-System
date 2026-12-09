from __future__ import annotations
from .common import threading, time
from .prompts import INSUFFICIENT, MAX_MODEL_LEN, MAX_NEW_TOKENS, MODEL_NAME, MODEL_REVISION, PLAIN_SYSTEM_PROMPT, SYSTEM_PROMPT, build_prompt, group_sources, normalize_chunks
from .validator import public_sources, validate_answer

# CELL 19. GPU 측정·RAGGenerator 모델 적재와 응답 생성
#
# 이 셀의 구성
#   gpu_memory_used_mb() : nvidia-smi로 GPU 전체 메모리 사용량(MB)을 읽는 도우미
#   RAGGenerator         : vLLM 엔진을 한 번만 적재해 두고 RAG 답변·일반 답변을 모두 생성하는 클래스
#     _load()                : (지연 로딩) vLLM 엔진과 토크나이저를 GPU에 적재
#     _generate()            : 메시지 → 답변 텍스트 + 측정값(토큰 수, 시간, GPU 메모리, 종료 이유)
#     create_response()      : 근거 기반(RAG) 답변. 검색 결과 → 출처 병합 → 프롬프트 → 생성 → 자동 검사
#     create_plain_response(): 근거 없는 일반 LLM 답변(비교 기준선)
#
# 같은 엔진·같은 디코딩 설정(temperature=0.0)을 쓰므로, 두 답변의 차이는 '근거 제공 여부'에서만 생깁니다.
#
# ※ time, threading은 앞 셀에서 import 되어 있다고 가정합니다.
#   MODEL_NAME, MODEL_REVISION, MAX_MODEL_LEN, MAX_NEW_TOKENS, INSUFFICIENT, SYSTEM_PROMPT,
#   PLAIN_SYSTEM_PROMPT는 CELL 16, normalize_chunks·group_sources·build_prompt는 CELL 17,
#   validate_answer·public_sources는 CELL 18에서 정의되어 있어야 합니다.

def gpu_memory_used_mb():
    """vLLM 작업 프로세스를 포함한 전체 GPU 사용량을 읽어 프로세스별 누락을 방지한다."""
    # 함수 안에서 import: 이 함수를 쓸 때만 불러오고, GPU 없는 환경에서도 셀 실행이 깨지지 않게 함
    import shutil
    import subprocess
    # nvidia-smi 명령이 설치되어 있지 않으면(GPU 없음) 측정 불가 → None
    if not shutil.which("nvidia-smi"):
        return None
    try:
        # GPU별 '사용 중인 메모리'만, 헤더·단위 없이 숫자로 출력하도록 요청 (5초 제한)
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            check=True, capture_output=True, text=True, timeout=5,
        )
        # 출력의 첫 줄(첫 번째 GPU)을 실수로 변환해 MB 단위로 반환
        return float(result.stdout.splitlines()[0].strip())
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        # 명령 실행 실패, 시간 초과, 출력 형식 이상 등은 측정만 포기하고 서비스는 계속 진행
        return None

class RAGGenerator:
    """무거운 모델은 한 번만 적재하고 RAG·비교 요청을 같은 엔진으로 처리한다."""

    def __init__(self, model_name=MODEL_NAME, revision=MODEL_REVISION, backend=None):
        self.model_name = model_name    # 불러올 모델 이름 (기본: CELL 16의 Qwen2.5-14B AWQ)
        self.revision = revision        # 모델·토크나이저 버전 고정값
        self.backend = backend          # 테스트용 대체 생성 함수. 주면 vLLM 없이 이 함수로 답변을 만듦
        self.llm = None                 # vLLM 엔진 (처음에는 비어 있음 = 지연 로딩)
        self.tokenizer = None
        self.gpu_name = None

    def _load(self):
        # 이미 테스트 백엔드를 쓰거나 엔진이 적재되어 있으면 다시 적재하지 않는다 (한 번만 적재)
        if self.backend is not None or self.llm is not None:
            return
        import torch
        from vllm import LLM
        # AWQ 양자화 모델은 CUDA GPU가 있어야 실행되므로, 없으면 명확한 오류로 중단
        if not torch.cuda.is_available():
            raise RuntimeError("vLLM AWQ 실행에는 CUDA GPU가 필요합니다.")
        self.llm = LLM(
          model=self.model_name, revision=self.revision, tokenizer_revision=self.revision,   # 모델·토크나이저 버전 고정
          quantization="awq", tensor_parallel_size=1, max_model_len=MAX_MODEL_LEN,           # AWQ 4비트, GPU 1장, 최대 길이 8192
          gpu_memory_utilization=0.65,    # GPU 메모리의 65%까지만 vLLM이 사용 (나머지는 임베딩 모델 등을 위해 남김)
          enforce_eager=True,             # CUDA 그래프를 쓰지 않음: 적재가 빠르고 메모리를 덜 쓰는 대신 생성은 다소 느릴 수 있음
          )
        self.tokenizer = self.llm.get_tokenizer()          # 채팅 템플릿 적용과 토큰 수 계산에 사용
        self.gpu_name = torch.cuda.get_device_name(0)      # 결과에 기록할 GPU 이름

    def _generate(self, messages):
        """토큰·시간·종료 이유를 같은 방식으로 기록해 cold/warm 비교를 가능하게 한다."""
        started = time.perf_counter()    # 생성 시간 측정 시작
        if self.backend is not None:
            # [테스트 경로] 대체 함수로 답변을 받는다. dict면 "text" 값을, 아니면 문자열로 변환
            result = self.backend(messages)
            text = result["text"].strip() if isinstance(result, dict) else str(result).strip()
            metrics = {"input_tokens": None, "output_tokens": None, "finish_reason": "test"}
        else:
            # [실제 경로] vLLM으로 생성
            from vllm import SamplingParams
            self._load()    # 아직 적재 전이면 여기서 적재 (첫 호출이 오래 걸리는 이유)
            # 메시지 목록(system/user)을 모델이 기대하는 채팅 형식 텍스트로 변환. 마지막에 '답변 시작' 표시를 붙임
            prompt = self.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            input_count = len(self.tokenizer.encode(prompt, add_special_tokens=False))   # 입력 토큰 수
            # 입력 + 답변 예약분이 모델 최대 길이를 넘으면 생성 전에 미리 오류로 막음
            if input_count + MAX_NEW_TOKENS > MAX_MODEL_LEN:
                raise ValueError(f"입력 {input_count} + 출력 예약 {MAX_NEW_TOKENS}가 {MAX_MODEL_LEN}을 초과합니다.")
            # nvidia-smi를 짧은 간격으로 읽어 별도 vLLM 프로세스가 쓰는 메모리도 측정한다.
            memory_before = gpu_memory_used_mb()                         # 생성 직전 GPU 메모리
            memory_samples, stop_sampling = [], threading.Event()        # 측정값 목록, 측정 종료 신호
            def sample_gpu_memory():
                # 생성이 끝날 때까지 0.25초마다 GPU 메모리를 읽어 목록에 쌓는다 (최대 사용량을 잡기 위함)
                while not stop_sampling.is_set():
                    value = gpu_memory_used_mb()
                    if value is not None:
                        memory_samples.append(value)
                    stop_sampling.wait(0.25)     # 0.25초 대기하되, 종료 신호가 오면 바로 깨어남
            sampler = threading.Thread(target=sample_gpu_memory, daemon=True)   # 생성과 동시에 도는 측정 스레드
            sampler.start()
            try:
                # temperature=0.0: 항상 가장 확률 높은 토큰을 고르는 결정적 생성 (같은 입력 → 같은 출력)
                output = self.llm.generate([prompt], SamplingParams(temperature=0.0, max_tokens=MAX_NEW_TOKENS))[0]
            finally:
                # 생성이 성공하든 오류가 나든 측정 스레드를 반드시 멈추고 정리
                stop_sampling.set()
                sampler.join()
            completion = output.outputs[0]      # 첫 번째(유일한) 생성 결과
            text = completion.text.strip()
            memory_after = gpu_memory_used_mb()     # 생성 직후 GPU 메모리
            # 생성 전·중·후 측정값을 모아 최대치를 구함 (None은 제외)
            peaks = memory_samples + [value for value in (memory_before, memory_after) if value is not None]
            metrics = {
                "input_tokens": input_count,
                "output_tokens": len(getattr(completion, "token_ids", []) or []),     # 생성한 토큰 수
                "finish_reason": getattr(completion, "finish_reason", None),          # "stop"(정상 종료) 또는 "length"(길이 제한으로 잘림)
                "gpu_total_memory_before_mb": memory_before,
                "gpu_total_memory_peak_mb": max(peaks) if peaks else None,
                "gpu_total_memory_after_mb": memory_after,
                "gpu_memory_scope": "whole_device_nvidia_smi_250ms_sampling",         # 측정 방식 표시: 장치 전체, 0.25초 간격
            }
        if not text:
            # 모델이 빈 문자열을 내면 정상 답변이 아니므로 오류 처리
            raise RuntimeError("생성 모델이 빈 답변을 반환했습니다.")
        # 답변 텍스트와, 측정값에 실행 정보를 더한 생성 메타데이터를 함께 반환
        return text, {
            **metrics, "generation_time_ms": round((time.perf_counter() - started) * 1000, 2),   # 총 소요 시간(ms)
            "generation_call_count": 1, "model": self.model_name, "revision": self.revision,
            "gpu": self.gpu_name, "max_new_tokens": MAX_NEW_TOKENS,
            "truncated": metrics["finish_reason"] == "length",     # 길이 제한으로 답변이 잘렸는지 (UI의 truncated 표시)
        }

    def create_response(self, question, retrieved_chunks):
        """검색 근거가 없으면 모델을 호출하지 않고, 있으면 한 번에 종합 답변한다.
        ★ 변경: '근거'는 인용 가능한 기사(기본: 근거 기사)만 센다. 검증 대상 기사만 있으면 근거 부족으로 처리한다."""
        # 질문이 문자열이 아니거나 공백뿐이면 오류
        if not isinstance(question, str) or not question.strip():
            raise ValueError("질문은 비어 있지 않은 문자열이어야 합니다.")
        chunks = normalize_chunks(retrieved_chunks)     # CELL 17: 입력 형태 통일, 빈 본문 거부
        sources = group_sources(chunks)                 # CELL 17: 기사 단위로 묶고, 인용 가능한 기사에만 번호 부여
        citable = [s for s in sources if s["number"] is not None]   # ★ 추가: [근거 N] 번호가 있는 기사
        target = [s for s in sources if s["number"] is None]        # ★ 추가: 검증 대상 기사(인용 불가)
        if not citable:                                             # ★ 변경: if not chunks → if not citable
            # 인용할 근거가 하나도 없으면 모델을 호출하지 않고 곧바로 '근거 부족' 응답을 반환 (GPU 시간 절약)
            return {
                "question": question.strip(), "answer": INSUFFICIENT, "sources": [],
                "target_articles": public_sources(target),          # ★ 추가
                "insufficient_evidence": True, "generation": None,
                "validation": {"auto_checks_ok": True, "errors": [], "checked_lines": 0},
                "fact_review": "pending_fact_review",     # 사람이 사실 검토를 해야 한다는 표시 (자동 검사는 형식·숫자만 봄)
            }
        # 시스템 프롬프트(규칙) + 사용자 메시지(질문과 근거 기사들)로 대화 구성
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_prompt(question, sources)},
        ]
        answer, generation = self._generate(messages)
        # CELL 18의 자동 검사. 인용 번호 N이 목록의 (N-1)번째와 맞도록 번호가 있는 기사만 넘긴다.
        validation = validate_answer(answer, citable)   # ★ 변경: 번호 1..N 이 citable 순서와 일치하도록 인용 가능 기사만 전달
        if generation["truncated"]:
            # 답변이 토큰 한계로 잘렸다면 검사 실패로 표시
            validation["errors"].append("출력 토큰 한계로 답변이 잘렸습니다.")
            validation["auto_checks_ok"] = False
        return {
            "question": question.strip(), "answer": answer, "sources": public_sources(citable),   # ★ 변경: 인용 가능 기사만
            "target_articles": public_sources(target),                                          # ★ 추가: 검증 대상 기사 정보
            # 모델이 정해진 '근거 부족' 문장 그대로 답했는지로 근거 부족 여부 판단
            "insufficient_evidence": answer == INSUFFICIENT, "generation": generation,
            "validation": validation, "fact_review": "pending_fact_review",
        }

    def create_plain_response(self, question):
        """동일 모델·디코딩의 no-RAG 기준선을 만들어 근거 제공 효과를 비교한다."""
        if not isinstance(question, str) or not question.strip():
            raise ValueError("질문은 비어 있지 않은 문자열이어야 합니다.")
        # 근거 기사도 RAG 지시도 없이 질문만 전달 (PLAIN_SYSTEM_PROMPT는 간결하게 답하라는 한 줄짜리 지시)
        answer, generation = self._generate([
            {"role": "system", "content": PLAIN_SYSTEM_PROMPT},
            {"role": "user", "content": question.strip()},
        ])
        return {
            "question": question.strip(), "answer": answer, "sources": [],   # 일반 답변은 출처 없음
            "generation": generation, "fact_review": "pending_fact_review",
        }

def _get_generator():
    """CELL 19에서 만든 generator를 재사용하고, 없으면 새로 만든다(모델은 첫 생성 때 적재)."""
    global generator
    if globals().get("generator") is None:
        generator = RAGGenerator()   # 답변 생성기(vLLM 기반) 생성
    return generator



# CELL 20.  Generator 실행

# 생성기 객체를 만든 뒤, 모델을 미리 GPU에 적재(사전 로딩)한다.
# - RAGGenerator(): 기본값(MODEL_NAME, MODEL_REVISION)으로 객체만 생성. 이 시점에는 모델이 아직 로드되지 않음(지연 로딩).
# - generator._load(): vLLM 엔진과 토크나이저를 지금 적재.
#   → 첫 질문 때 모델 적재 시간이 섞이지 않게 해서 cold/warm 시간 측정을 공정하게 만든다.
# 주의: CUDA GPU가 없으면 RuntimeError가 발생하고, 적재에는 수 분이 걸릴 수 있다.

import sys

def _fileno_fallback(stream, fd):
    # 주피터/코랩에서는 sys.stdout, sys.stderr가 파일이 아니라 노트북이 가로채는 객체라서
    # .fileno()를 호출하면 오류가 날 수 있다. (vLLM이 적재 중 이 메서드를 호출하는 경우가 있음)
    # 그래서 fileno()가 항상 지정한 번호(fd)를 돌려주도록 덮어쓴다.
    stream.fileno = lambda: fd


def load_generator():
    global generator
    # 표준 출력(stdout)은 파일 디스크립터 1번, 표준 오류(stderr)는 2번이 관례적인 번호다.
    _fileno_fallback(sys.stdout, 1)
    _fileno_fallback(sys.stderr, 2)

    # 1) RAGGenerator()로 객체만 만들고(지연 로딩), 2) _load()로 vLLM 엔진과 토크나이저를 GPU에 즉시 적재한다.
    # 결과는 전역 변수 generator에 저장되며, 서버 셀의 _get_generator()가 이 객체를 재사용한다.
    generator = RAGGenerator(); generator._load()
