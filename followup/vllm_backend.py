"""Qwen AWQ 모델을 vLLM으로 감싸는 선택적 백엔드."""

from __future__ import annotations

DEFAULT_MODEL_ID = "Qwen/Qwen2.5-14B-Instruct-AWQ"


class VLLMChat:
    """`rewrite(..., llm_fn=...)`에 주입 가능한 vLLM 채팅 호출 객체."""

    def __init__(
        self,
        model_id: str = DEFAULT_MODEL_ID,
        max_model_len: int = 8192,
        gpu_memory_utilization: float = 0.9,
    ) -> None:
        import torch
        from vllm import LLM, SamplingParams

        if not torch.cuda.is_available():
            raise RuntimeError("CUDA GPU가 필요합니다. VSCode에서도 L4 런타임을 사용하세요.")
        gpu_name = torch.cuda.get_device_name(0)
        if "L4" not in gpu_name.upper():
            raise RuntimeError(f"이 평가는 L4 전용입니다. 현재 GPU: {gpu_name}")

        self.model_id = model_id
        self.gpu_name = gpu_name
        self._llm = LLM(
            model=model_id,
            quantization="awq",
            max_model_len=max_model_len,
            gpu_memory_utilization=gpu_memory_utilization,
            enforce_eager=True,
        )
        self._sampling_params = SamplingParams(temperature=0, max_tokens=256)

    def __call__(self, prompt: str) -> str:
        messages = [{"role": "user", "content": prompt}]
        outputs = self._llm.chat([messages], sampling_params=self._sampling_params)
        return outputs[0].outputs[0].text.strip()
