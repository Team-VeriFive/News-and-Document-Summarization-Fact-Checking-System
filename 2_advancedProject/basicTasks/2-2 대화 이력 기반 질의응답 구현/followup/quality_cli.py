"""저장된 RAG 결과의 보정 전후 평가 입력을 만드는 명령행 도구."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .quality_evaluation import write_paired_answer_outputs


def main() -> int:
    parser = argparse.ArgumentParser(
        description="저장된 RAG JSONL을 답변 보정 전후 평가 입력으로 변환합니다"
    )
    parser.add_argument(
        "--input", type=Path, required=True,
        help="question_id와 RAG 객체를 가진 JSONL. rag 키가 없으면 각 줄 전체를 RAG로 사용",
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument(
        "--sentinel", default="근거 부족: 제공된 문서만으로는 답할 수 없습니다."
    )
    args = parser.parse_args()

    rows = []
    with args.input.open("r", encoding="utf-8") as handle:
        for line_number, raw in enumerate(handle, start=1):
            if not raw.strip():
                continue
            try:
                row = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"{args.input}:{line_number} JSON 파싱 실패: {exc}") from exc
            if not isinstance(row, dict):
                raise SystemExit(f"{args.input}:{line_number} 각 줄은 JSON 객체여야 합니다")
            rows.append(row)
    metadata = write_paired_answer_outputs(
        rows, args.output_dir, sentinel=args.sentinel
    )
    print(json.dumps(metadata["summary"], ensure_ascii=False, indent=2))
    print(f"저장 완료: {args.output_dir}")
    print("다음 단계: 사람 검수 answer_cases.jsonl로 before/after를 각각 answer_evaluator.py에 입력하세요.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
