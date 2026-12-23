#!/usr/bin/env python3
"""같은 정답 세트에 대한 검색 결과 2개 이상을 나란히 비교한다.

용도: 하이브리드 가중치(벡터:키워드 = 0.7:0.3 vs 0.3:0.7), 리랭커 on/off,
임베딩 모델 교체처럼 검색 설정만 바꾼 실행들을 같은 질문 세트로 평가한 뒤,
어느 설정이 좋은지 수치로 비교한다.

입력: --run "이름=결과JSONL경로" 형식을 2개 이상 지정한다.
출력: 설정별 요약 지표 비교표(마크다운) + 질문별 first_hit_rank 비교 JSON.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from search_evaluator import evaluate, load_cases, load_results

COMPARE_METRICS = ("hit@1", "hit@3", "hit@5", "mrr", "ndcg@3", "latency_ms_avg", "latency_ms_p95")


def _format_value(value: Any) -> str:
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.3f}"
    return str(value)


def compare_runs(cases_path: Path, runs: list[tuple[str, Path]], ks: tuple[int, ...]) -> dict[str, Any]:
    cases = load_cases(cases_path)
    reports: dict[str, dict[str, Any]] = {}
    for name, results_path in runs:
        results = load_results(results_path)
        reports[name] = evaluate(cases, results, ks)

    comparison_rows = []
    for name, report in reports.items():
        summary = report["summary"]
        row = {"run": name}
        for metric in COMPARE_METRICS:
            row[metric] = summary.get(metric)
        comparison_rows.append(row)

    # 질문별 정답 문서 최초 등장 순위 비교 — 어느 질문에서 갈리는지 찾는 용도
    per_question: dict[str, dict[str, Any]] = {}
    for name, report in reports.items():
        for item in report["per_question"]:
            entry = per_question.setdefault(item["question_id"], {"question_id": item["question_id"]})
            entry[name] = {
                "first_hit_rank": item.get("first_hit_rank"),
                "mrr": item["metrics"].get("mrr"),
            }

    return {"comparison": comparison_rows, "per_question": per_question}


def to_markdown(comparison: list[dict[str, Any]]) -> str:
    headers = ["run", *COMPARE_METRICS]
    lines = [
        "| " + " | ".join(headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    for row in comparison:
        lines.append("| " + " | ".join(_format_value(row.get(h)) for h in headers) + " |")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="검색 설정별 평가 결과를 같은 정답 세트로 비교합니다")
    parser.add_argument("--cases", type=Path, required=True, help="평가 질문 JSONL")
    parser.add_argument(
        "--run",
        action="append",
        required=True,
        help='이름=결과JSONL경로 형식. 2개 이상 반복 지정. 예: --run "vec0.7=runs/vec07.jsonl" --run "vec0.3=runs/vec03.jsonl"',
    )
    parser.add_argument("--ks", default="1,3,5", help="쉼표로 구분한 k 값")
    parser.add_argument("--out-dir", type=Path, default=Path("outputs"))
    parser.add_argument("--prefix", default="comparison")
    args = parser.parse_args()

    runs: list[tuple[str, Path]] = []
    for raw in args.run:
        if "=" not in raw:
            raise SystemExit(f'--run 형식 오류: "{raw}" (이름=경로 형식이어야 합니다)')
        name, _, path = raw.partition("=")
        runs.append((name.strip(), Path(path.strip())))
    if len(runs) < 2:
        raise SystemExit("비교하려면 --run을 2개 이상 지정하세요")
    if len({name for name, _ in runs}) != len(runs):
        raise SystemExit("--run 이름이 중복됐습니다")

    ks = tuple(sorted({int(part) for part in args.ks.split(",") if part.strip()}))
    result = compare_runs(args.cases, runs, ks)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    md_path = args.out_dir / f"{args.prefix}_table.md"
    json_path = args.out_dir / f"{args.prefix}_per_question.json"
    md_path.write_text(to_markdown(result["comparison"]) + "\n", encoding="utf-8")
    json_path.write_text(json.dumps(result["per_question"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(to_markdown(result["comparison"]))
    print(f"\n저장 완료:\n- {md_path}\n- {json_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
