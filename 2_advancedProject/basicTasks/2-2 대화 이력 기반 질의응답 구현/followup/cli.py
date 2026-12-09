"""VSCode/Colab에서 실행하는 14B AWQ 후속 질문 재작성 평가 CLI."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .evaluation import run_evaluation
from .vllm_backend import DEFAULT_MODEL_ID, VLLMChat


def main() -> None:
    parser = argparse.ArgumentParser(description="VeriFive 후속 질문 재작성 14B 실측")
    parser.add_argument("--model-id", default=DEFAULT_MODEL_ID)
    parser.add_argument("--output", default="results/rewrite_results_14b.jsonl")
    parser.add_argument("--max-model-len", type=int, default=8192)
    parser.add_argument("--gpu-memory-utilization", type=float, default=0.9)
    args = parser.parse_args()

    llm = VLLMChat(
        model_id=args.model_id,
        max_model_len=args.max_model_len,
        gpu_memory_utilization=args.gpu_memory_utilization,
    )
    print(f"GPU: {llm.gpu_name}")
    print(f"모델 로드 완료: {llm.model_id}")

    rows = run_evaluation(
        llm_fn=llm,
        model_id=llm.model_id,
        output_path=args.output,
        evaluation_scope="팀 서비스 모델 14B AWQ + vLLM L4 실측",
    )
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))

    succeeded = [row for row in rows if "error" not in row]
    followup_rows = [row for row in succeeded if row["expected_is_followup"]]
    followup_accuracy = (
        sum(row["is_followup"] == row["expected_is_followup"] for row in followup_rows)
        / len(followup_rows)
        if followup_rows
        else 0.0
    )
    fallback_count = sum(row["used_fallback"] for row in succeeded)
    average_latency = (
        sum(row["latency_sec"] for row in rows) / len(rows) if rows else 0.0
    )
    print(
        f"요약: 성공 {len(succeeded)}/{len(rows)}, "
        f"후속 판별 정확도 {followup_accuracy:.1%}, "
        f"폼백 {fallback_count}건, 평균 {average_latency:.3f}초"
    )
    print(f"저장 완료: {Path(args.output).resolve()}")


if __name__ == "__main__":
    main()
