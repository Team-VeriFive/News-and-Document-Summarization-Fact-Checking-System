#!/usr/bin/env python3
"""검색 결과의 Hit@k / Recall@k / Precision@k / MRR / nDCG@k를 계산한다.

입력은 모두 JSONL이다. 모델이나 검색기에 종속되지 않도록, 이 도구는 정답 ID와
검색 결과 ID만 비교한다. 따라서 FAISS, pgvector, 하이브리드 검색, 리랭커 결과를
같은 형식으로 내보내면 공정하게 비교할 수 있다.
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from statistics import mean
from typing import Any, Iterable


@dataclass(frozen=True)
class EvalCase:
    question_id: str
    relevant_doc_ids: tuple[str, ...]
    question: str = ""
    category: str = "default"
    notes: str = ""


@dataclass(frozen=True)
class RetrievalResult:
    question_id: str
    ranked_doc_ids: tuple[str, ...]
    latency_ms: float | None = None
    retriever: str = "unknown"


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_number, raw in enumerate(handle, start=1):
            line = raw.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number} JSON 파싱 실패: {exc}") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_number} 각 줄은 JSON 객체여야 합니다")
            row["__line_number"] = line_number
            rows.append(row)
    return rows


def _as_str_list(
    value: Any, field: str, source: str, *, allow_empty: bool = False
) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(item, str) and item for item in value):
        raise ValueError(f"{source}: {field}는 비어 있지 않은 문자열 목록이어야 합니다")
    if not value and not allow_empty:
        raise ValueError(f"{source}: {field}에는 최소 1개의 정답 문서 ID가 필요합니다")
    return tuple(value)


def load_cases(path: Path) -> dict[str, EvalCase]:
    cases: dict[str, EvalCase] = {}
    for row in _load_jsonl(path):
        source = f"{path}:{row['__line_number']}"
        question_id = row.get("question_id") or row.get("query_id")
        if not isinstance(question_id, str) or not question_id:
            raise ValueError(f"{source}: question_id가 필요합니다")
        if question_id in cases:
            raise ValueError(f"{source}: 중복 question_id={question_id}")
        relevant = _as_str_list(row.get("relevant_doc_ids"), "relevant_doc_ids", source)
        if len(set(relevant)) != len(relevant):
            raise ValueError(f"{source}: relevant_doc_ids에 중복이 있습니다")
        cases[question_id] = EvalCase(
            question_id=question_id,
            relevant_doc_ids=relevant,
            question=str(row.get("question", "")),
            category=str(row.get("category", "default")),
            notes=str(row.get("notes", "")),
        )
    if not cases:
        raise ValueError(f"{path}: 평가 질문이 없습니다")
    return cases


def load_results(path: Path) -> dict[str, RetrievalResult]:
    results: dict[str, RetrievalResult] = {}
    for row in _load_jsonl(path):
        source = f"{path}:{row['__line_number']}"
        question_id = row.get("question_id") or row.get("query_id")
        if not isinstance(question_id, str) or not question_id:
            raise ValueError(f"{source}: question_id가 필요합니다")
        if question_id in results:
            raise ValueError(f"{source}: 중복 question_id={question_id}")
        # 검색 실패나 0건 결과를 더미 ID 없이 기록하고 0점으로 평가한다.
        ranked = _as_str_list(
            row.get("ranked_doc_ids"), "ranked_doc_ids", source, allow_empty=True
        )
        latency = row.get("latency_ms")
        if latency is not None:
            if not isinstance(latency, (int, float)) or latency < 0:
                raise ValueError(f"{source}: latency_ms는 0 이상의 숫자여야 합니다")
            latency = float(latency)
        results[question_id] = RetrievalResult(
            question_id=question_id,
            ranked_doc_ids=ranked,
            latency_ms=latency,
            retriever=str(row.get("retriever", "unknown")),
        )
    if not results:
        raise ValueError(f"{path}: 검색 결과가 없습니다")
    return results


def _dcg(relevance: Iterable[int]) -> float:
    return sum(rel / math.log2(index + 1) for index, rel in enumerate(relevance, start=1))


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * percentile
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)


def evaluate(
    cases: dict[str, EvalCase],
    results: dict[str, RetrievalResult],
    ks: tuple[int, ...] = (1, 3, 5),
) -> dict[str, Any]:
    if not ks or any(k <= 0 for k in ks):
        raise ValueError("ks는 1 이상의 양수여야 합니다")

    missing_result_ids = sorted(set(cases) - set(results))
    unknown_result_ids = sorted(set(results) - set(cases))

    per_question: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []
    latencies: list[float] = []

    for question_id in sorted(cases):
        case = cases[question_id]
        result = results.get(question_id)
        if result is None:
            failures.append({
                "question_id": question_id,
                "category": case.category,
                "failure_type": "missing_result",
                "detail": "검색 결과가 없어 0점 처리했습니다",
            })
            per_question.append({
                "question_id": question_id,
                "category": case.category,
                "retriever": None,
                "latency_ms": None,
                "metrics": {f"hit@{k}": 0.0 for k in ks}
                | {f"recall@{k}": 0.0 for k in ks}
                | {f"precision@{k}": 0.0 for k in ks}
                | {"mrr": 0.0}
                | {f"ndcg@{k}": 0.0 for k in ks},
            })
            continue

        ranked = list(result.ranked_doc_ids)
        if len(set(ranked)) != len(ranked):
            failures.append({
                "question_id": question_id,
                "category": case.category,
                "failure_type": "duplicate_ranked_doc_id",
                "detail": "같은 문서 ID가 순위 목록에 중복됐습니다",
            })
        relevant = set(case.relevant_doc_ids)
        metrics: dict[str, float] = {}
        for k in ks:
            top_k = ranked[:k]
            hit_count = len(set(top_k) & relevant)
            metrics[f"hit@{k}"] = float(hit_count > 0)
            metrics[f"recall@{k}"] = hit_count / len(relevant)
            metrics[f"precision@{k}"] = hit_count / k
            binary_relevance = [1 if doc_id in relevant else 0 for doc_id in top_k]
            ideal_count = min(len(relevant), k)
            idcg = _dcg([1] * ideal_count)
            metrics[f"ndcg@{k}"] = (_dcg(binary_relevance) / idcg) if idcg else 0.0

        first_hit_rank = next(
            (rank for rank, doc_id in enumerate(ranked, start=1) if doc_id in relevant),
            None,
        )
        metrics["mrr"] = 1.0 / first_hit_rank if first_hit_rank else 0.0

        if first_hit_rank is None:
            failures.append({
                "question_id": question_id,
                "category": case.category,
                "failure_type": "no_relevant_hit",
                "detail": "반환된 순위 전체에 정답 문서가 없습니다",
                "ranked_doc_ids": ranked,
                "relevant_doc_ids": list(case.relevant_doc_ids),
            })

        if result.latency_ms is not None:
            latencies.append(result.latency_ms)

        per_question.append({
            "question_id": question_id,
            "category": case.category,
            "retriever": result.retriever,
            "latency_ms": result.latency_ms,
            "ranked_doc_ids": ranked,
            "relevant_doc_ids": list(case.relevant_doc_ids),
            "first_hit_rank": first_hit_rank,
            "metrics": metrics,
        })

    metric_names = sorted({name for item in per_question for name in item["metrics"]})
    summary: dict[str, Any] = {
        "question_count": len(cases),
        "result_count": len(results),
        "missing_result_count": len(missing_result_ids),
        "unknown_result_count": len(unknown_result_ids),
        "ks": list(ks),
    }
    for name in metric_names:
        summary[name] = mean(item["metrics"][name] for item in per_question)
    if latencies:
        summary["latency_ms_avg"] = mean(latencies)
        summary["latency_ms_p50"] = _percentile(latencies, 0.50)
        summary["latency_ms_p95"] = _percentile(latencies, 0.95)

    by_category: dict[str, list[dict[str, Any]]] = {}
    for item in per_question:
        by_category.setdefault(str(item["category"]), []).append(item)
    summary["by_category"] = {
        category: {
            "question_count": len(items),
            **{
                name: mean(item["metrics"][name] for item in items)
                for name in metric_names
            },
        }
        for category, items in sorted(by_category.items())
    }

    return {
        "summary": summary,
        "per_question": per_question,
        "failures": failures,
        "warnings": {
            "missing_result_question_ids": missing_result_ids,
            "unknown_result_question_ids": unknown_result_ids,
        },
    }


def write_outputs(report: dict[str, Any], out_dir: Path, prefix: str = "search_eval") -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    summary_path = out_dir / f"{prefix}_summary.json"
    detail_path = out_dir / f"{prefix}_per_question.jsonl"
    failure_path = out_dir / f"{prefix}_failures.jsonl"

    summary_path.write_text(
        json.dumps(report["summary"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    with detail_path.open("w", encoding="utf-8") as handle:
        for row in report["per_question"]:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    with failure_path.open("w", encoding="utf-8") as handle:
        for row in report["failures"]:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"summary": summary_path, "per_question": detail_path, "failures": failure_path}


def _parse_ks(raw: str) -> tuple[int, ...]:
    try:
        values = tuple(sorted({int(part.strip()) for part in raw.split(",") if part.strip()}))
    except ValueError as exc:
        raise argparse.ArgumentTypeError("k는 쉼표로 구분한 정수여야 합니다") from exc
    if not values or any(value <= 0 for value in values):
        raise argparse.ArgumentTypeError("k는 1 이상의 양수여야 합니다")
    return values


def main() -> int:
    parser = argparse.ArgumentParser(description="RAG 검색 결과를 정답 문서 ID 기준으로 평가합니다")
    parser.add_argument("--cases", type=Path, required=True, help="평가 질문 JSONL")
    parser.add_argument("--results", type=Path, required=True, help="검색 결과 JSONL")
    parser.add_argument("--out-dir", type=Path, default=Path("outputs"))
    parser.add_argument("--prefix", default="search_eval")
    parser.add_argument("--ks", type=_parse_ks, default=(1, 3, 5), help="예: 1,3,5")
    args = parser.parse_args()

    report = evaluate(load_cases(args.cases), load_results(args.results), args.ks)
    paths = write_outputs(report, args.out_dir, args.prefix)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    print("\n저장 완료:")
    for name, path in paths.items():
        print(f"- {name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
