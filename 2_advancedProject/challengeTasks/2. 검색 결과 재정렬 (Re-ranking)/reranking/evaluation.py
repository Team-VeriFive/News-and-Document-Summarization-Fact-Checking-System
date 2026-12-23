"""같은 후보 집합에서 기존 검색과 재정렬의 기사 단위 성능을 비교한다."""

from __future__ import annotations

import csv
import json
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any


KS = (1, 3, 5, 10)
METRIC_NAMES = tuple(f"Hit@{k}" for k in KS) + ("MRR@10",)


@dataclass(frozen=True)
class EvalCase:
    question_id: str
    question: str
    gold_article_ids: tuple[str, ...]


def load_eval_set(path: str | Path) -> list[EvalCase]:
    """``question_id,question,gold_article_ids`` CSV를 읽고 검증한다."""
    cases: list[EvalCase] = []
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"question_id", "question", "gold_article_ids"}
        if set(reader.fieldnames or ()) != required:
            raise ValueError(f"평가 CSV 컬럼은 {sorted(required)}여야 합니다.")
        seen_ids: set[str] = set()
        for line_number, row in enumerate(reader, 2):
            question_id = (row.get("question_id") or "").strip()
            question = (row.get("question") or "").strip()
            golds = tuple(
                dict.fromkeys(
                    value.strip()
                    for value in (row.get("gold_article_ids") or "").split("|")
                    if value.strip()
                )
            )
            if not question_id or question_id in seen_ids:
                raise ValueError(f"{line_number}행: question_id가 비었거나 중복됐습니다.")
            if not question or not golds:
                raise ValueError(f"{line_number}행: question과 정답 URL이 필요합니다.")
            seen_ids.add(question_id)
            cases.append(EvalCase(question_id, question, golds))
    if not cases:
        raise ValueError("평가 문항이 비어 있습니다.")
    return cases


def article_id(item: Mapping[str, Any]) -> str:
    value = item.get("article_id") or item.get("url")
    if not isinstance(value, str) or not value.strip():
        raise ValueError("검색 결과에 article_id 또는 url이 필요합니다.")
    return value.strip()


def deduplicate_articles(results: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """첫 등장 순위를 유지하며 기사당 최상위 청크 하나만 남긴다."""
    seen: set[str] = set()
    ranked: list[Mapping[str, Any]] = []
    for item in results:
        current_id = article_id(item)
        if current_id in seen:
            continue
        seen.add(current_id)
        ranked.append(item)
    return ranked


def first_gold_rank(
    ranked_articles: Sequence[Mapping[str, Any]], gold_article_ids: Iterable[str]
) -> int | None:
    golds = set(gold_article_ids)
    return next(
        (
            rank
            for rank, item in enumerate(ranked_articles, 1)
            if article_id(item) in golds
        ),
        None,
    )


def hit_at(rank: int | None, k: int) -> float:
    return float(rank is not None and rank <= k)


def reciprocal_rank_at(rank: int | None, k: int) -> float:
    return 1.0 / rank if rank is not None and rank <= k else 0.0


def metrics_for_ranks(ranks: Sequence[int | None]) -> dict[str, float]:
    if not ranks:
        raise ValueError("지표 계산에는 하나 이상의 문항이 필요합니다.")
    metrics = {
        f"Hit@{k}": sum(hit_at(rank, k) for rank in ranks) / len(ranks)
        for k in KS
    }
    metrics["MRR@10"] = sum(reciprocal_rank_at(rank, 10) for rank in ranks) / len(ranks)
    return metrics


def compare_metrics(detail_rows: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """적용 전·후와 후-전 차이를 같은 문항 전체에 대해 계산한다."""
    output: list[dict[str, Any]] = []
    values: dict[str, dict[str, float]] = {}
    for method in ("before", "after"):
        ranks = [row[f"{method}_first_gold_rank"] for row in detail_rows]
        values[method] = metrics_for_ranks(ranks)
        output.append({
            "method": method,
            "question_count": len(ranks),
            **values[method],
        })
    output.append({
        "method": "delta(after-before)",
        "question_count": len(detail_rows),
        **{
            name: values["after"][name] - values["before"][name]
            for name in METRIC_NAMES
        },
    })
    return output


BASELINE_GROUPS = ("already_top1", "top2_3", "rank4_10", "rank11_plus", "candidate_miss")
BASELINE_GROUP_LABELS = {
    "already_top1": "기존 1위",
    "top2_3": "기존 2~3위",
    "rank4_10": "기존 4~10위",
    "rank11_plus": "기존 11위 이하",
    "candidate_miss": "후보 밖 누락",
}


def baseline_group(before_rank: int | None) -> str:
    """재정렬 전 순위로 문항을 나누며 후보 밖 누락은 별도로 둔다."""
    if before_rank is None:
        return "candidate_miss"
    if before_rank == 1:
        return "already_top1"
    if before_rank <= 3:
        return "top2_3"
    if before_rank <= 10:
        return "rank4_10"
    return "rank11_plus"


def _optional_rank(value: Any) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def _rank_outcome(before: int | None, after: int | None) -> str:
    if before is None and after is not None:
        return "improved"
    if before is not None and after is None:
        return "worsened"
    if before is None:
        return "unchanged"
    if after < before:
        return "improved"
    if after > before:
        return "worsened"
    return "unchanged"


def effectiveness_from_detail(detail_rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """전체 평균이 가리는 난이도별 실익과 후보 누락을 분리해 요약한다."""
    if not detail_rows:
        raise ValueError("실효성 분석에는 하나 이상의 문항이 필요합니다.")

    rows: list[dict[str, Any]] = []
    for original in detail_rows:
        row = dict(original)
        before = _optional_rank(row.get("before_first_gold_rank"))
        after = _optional_rank(row.get("after_first_gold_rank"))
        row["before_first_gold_rank"] = before
        row["after_first_gold_rank"] = after
        row["baseline_group"] = baseline_group(before)
        row["rank_outcome"] = _rank_outcome(before, after)
        rows.append(row)

    groups: list[dict[str, Any]] = []
    for group in BASELINE_GROUPS:
        selected = [row for row in rows if row["baseline_group"] == group]
        output: dict[str, Any] = {
            "baseline_group": group,
            "question_count": len(selected),
            "improved_count": sum(row["rank_outcome"] == "improved" for row in selected),
            "worsened_count": sum(row["rank_outcome"] == "worsened" for row in selected),
        }
        if selected:
            metrics = {
                item["method"]: item
                for item in compare_metrics(selected)
            }
            for name in METRIC_NAMES:
                output[f"before_{name}"] = metrics["before"][name]
                output[f"after_{name}"] = metrics["after"][name]
                output[f"delta_{name}"] = metrics["delta(after-before)"][name]
        else:
            for name in METRIC_NAMES:
                output[f"before_{name}"] = None
                output[f"after_{name}"] = None
                output[f"delta_{name}"] = None
        groups.append(output)

    hard_rows = [
        row for row in rows
        if row["before_first_gold_rank"] is not None
        and row["before_first_gold_rank"] > 3
    ]
    improved = sum(row["rank_outcome"] == "improved" for row in rows)
    hard_improved = sum(row["rank_outcome"] == "improved" for row in hard_rows)
    if not hard_rows:
        evidence_status = "insufficient_hard_cases"
    elif hard_improved == 0:
        evidence_status = "no_hard_case_improvement"
    else:
        evidence_status = "hard_case_improvement_observed"

    return {
        "question_count": len(rows),
        "candidate_hit_count": sum(row["before_first_gold_rank"] is not None for row in rows),
        "candidate_miss_count": sum(row["before_first_gold_rank"] is None for row in rows),
        "candidate_miss_recovered_count": sum(
            row["before_first_gold_rank"] is None
            and row["after_first_gold_rank"] is not None
            for row in rows
        ),
        "improved_count": improved,
        "worsened_count": sum(row["rank_outcome"] == "worsened" for row in rows),
        "unchanged_count": sum(row["rank_outcome"] == "unchanged" for row in rows),
        "top3_only_improvement_count": sum(
            row["rank_outcome"] == "improved"
            and row["before_first_gold_rank"] is not None
            and row["before_first_gold_rank"] <= 3
            for row in rows
        ),
        "hard_case_count": len(hard_rows),
        "hard_improved_count": hard_improved,
        "hard_worsened_count": sum(row["rank_outcome"] == "worsened" for row in hard_rows),
        "evidence_status": evidence_status,
        "mean_retrieval_ms": sum(float(row.get("retrieval_ms") or 0.0) for row in rows) / len(rows),
        "mean_rerank_ms": sum(float(row.get("rerank_ms") or 0.0) for row in rows) / len(rows),
        "mean_total_ms": sum(float(row.get("total_ms") or 0.0) for row in rows) / len(rows),
        "groups": groups,
    }


def build_effectiveness_summary(effectiveness: Mapping[str, Any]) -> str:
    """유지·제거 판정에 필요한 증거를 기존 성능 홍보와 분리해 표시한다."""
    status_messages = {
        "insufficient_hard_cases": (
            "기존 검색에서 정답이 4위 이하인 문항이 없어 Reranker의 필요성을 판정할 수 없다. "
            "현재 결과는 실효성 입증 근거가 아니며, 독립 평가 문항을 추가해야 한다."
        ),
        "no_hard_case_improvement": (
            "기존 4위 이하 문항에서 개선이 확인되지 않는다. 추가 지연을 감수하고 유지할 근거가 약하므로 "
            "제거 또는 조건적 적용을 우선 검토한다."
        ),
        "hard_case_improvement_observed": (
            "기존 4위 이하 문항에서 개선이 확인된다. 다만 악화 문항과 추가 지연을 함께 검토한 뒤 "
            "유지·조건적 적용 여부를 결정한다."
        ),
    }
    lines = [
        "# Reranker 유지·제거 판정 리포트",
        "",
        "## 판정",
        "",
        status_messages[str(effectiveness["evidence_status"])],
        "",
        f"- 전체 문항: {effectiveness['question_count']}개",
        f"- 개선·악화·유지: {effectiveness['improved_count']}·{effectiveness['worsened_count']}·{effectiveness['unchanged_count']}개",
        f"- 기존 4위 이하 문항: {effectiveness['hard_case_count']}개 (그중 개선 {effectiveness['hard_improved_count']}개, 악화 {effectiveness['hard_worsened_count']}개)",
        f"- 기존 1~3위 문항만 개선: {effectiveness['top3_only_improvement_count']}개",
        f"- 후보 안 정답 비율: {effectiveness['candidate_hit_count']}/{effectiveness['question_count']}",
        f"- 후보 밖 누락: {effectiveness['candidate_miss_count']}개 (재정렬로 복구 {effectiveness['candidate_miss_recovered_count']}개)",
        "",
        "후보 밖 누락은 기존 검색의 재현율 문제다. Reranker는 같은 후보 안의 순서만 바꾸므로 이 문항의 개선 여부로 실효성을 판정하지 않는다.",
        "",
        "## 기존 검색 순위별 비교",
        "",
        "| 기존 정답 순위 | 문항 | 개선 | 악화 | Hit@1 전 | Hit@1 후 | MRR@10 전 | MRR@10 후 | MRR 변화 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in effectiveness["groups"]:
        def format_value(value: Any, signed: bool = False) -> str:
            if value is None:
                return "-"
            return f"{float(value):+.4f}" if signed else f"{float(value):.4f}"

        lines.append(
            f"| {BASELINE_GROUP_LABELS[row['baseline_group']]} | {row['question_count']} "
            f"| {row['improved_count']} | {row['worsened_count']} "
            f"| {format_value(row['before_Hit@1'])} | {format_value(row['after_Hit@1'])} "
            f"| {format_value(row['before_MRR@10'])} | {format_value(row['after_MRR@10'])} "
            f"| {format_value(row['delta_MRR@10'], signed=True)} |"
        )
    lines.extend([
        "",
        "## 추가 처리 시간",
        "",
        f"- 기존 검색 평균: {effectiveness['mean_retrieval_ms']:.1f} ms",
        f"- 재정렬 추가 평균: {effectiveness['mean_rerank_ms']:.1f} ms",
        f"- 재정렬 포함 전체 평균: {effectiveness['mean_total_ms']:.1f} ms",
        "",
        "## 해석 규칙",
        "",
        "1. 기존 4위 이하 문항이 없거나 너무 적으면 실효성 판정을 보류하고 독립 문항을 추가한다.",
        "2. 기존 1~3위 문항만 좋아지고 4위 이하 문항의 이득이 없으면 제거 또는 조건적 적용을 검토한다.",
        "3. 4위 이하 문항의 이득이 있어도 악화 문항과 추가 지연이 팀의 서비스 기준에 맞는지 확인한다.",
        "4. 후보 밖 누락은 평가에서 제외하지 말고 기존 검색 개선 과제로 분리한다.",
        "",
        "기존 16문항은 회귀 기준으로 유지하되, 새 문항은 독립적으로 만든 뒤 기존 검색 순위를 보고 그룹을 나눈다. 어려운 문항만 골라 전체 지표를 다시 계산하지 않는다.",
        "",
    ])
    return "\n".join(lines)


def _rank_status(before: int | None, after: int | None) -> str:
    if before is not None and after is not None:
        return "both_ranked"
    if before is None and after is not None:
        return "newly_found"
    if before is not None and after is None:
        return "lost"
    return "both_missing"


def _public_ranking(ranked: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for rank, item in enumerate(ranked, 1):
        rows.append({
            "rank": rank,
            "article_id": article_id(item),
            "chunk_id": item.get("chunk_id"),
            "title": item.get("title"),
            "retrieval_rank": item.get("retrieval_rank", rank),
            "retrieval_score": item.get("retrieval_score", item.get("score")),
            "rerank_score": item.get("rerank_score"),
        })
    return rows


def evaluate_cases(
    cases: Sequence[EvalCase],
    search_db: Callable[..., Sequence[Mapping[str, Any]]],
    reranker: Any,
    *,
    candidate_k: int = 100,
    min_score: float = 0.2,
    available_article_ids: Iterable[str] | None = None,
    metadata: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """문항마다 후보 1회 검색·1회 재정렬 후 원시 순위와 지표를 만든다.

    정답이 DB에 없어도 문항을 분모에서 제외하지 않는다. 모델·DB 오류도 삼키지
    않고 중단하므로, 완료된 결과만 비교표로 저장된다.
    """
    if not cases:
        raise ValueError("평가 문항이 비어 있습니다.")
    if not isinstance(candidate_k, int) or isinstance(candidate_k, bool) or candidate_k < 1:
        raise ValueError("candidate_k는 1 이상의 정수여야 합니다.")
    available = set(available_article_ids) if available_article_ids is not None else None
    details: list[dict[str, Any]] = []
    rankings: list[dict[str, Any]] = []

    for case in cases:
        started = time.perf_counter()
        candidates = list(search_db(
            query=case.question,
            article_ids=None,
            top_k=candidate_k,
            min_score=min_score,
        ))
        retrieval_ms = (time.perf_counter() - started) * 1000

        rerank_started = time.perf_counter()
        reranked = reranker.rerank(case.question, candidates, top_k=candidate_k)
        rerank_ms = (time.perf_counter() - rerank_started) * 1000

        before_articles = deduplicate_articles(candidates)
        after_articles = deduplicate_articles(reranked)
        before_rank = first_gold_rank(before_articles, case.gold_article_ids)
        after_rank = first_gold_rank(after_articles, case.gold_article_ids)
        missing = (
            [url for url in case.gold_article_ids if url not in available]
            if available is not None
            else []
        )
        rank_change = (
            before_rank - after_rank
            if before_rank is not None and after_rank is not None
            else None
        )
        detail = {
            "question_id": case.question_id,
            "question": case.question,
            "gold_article_ids": "|".join(case.gold_article_ids),
            "n_gold": len(case.gold_article_ids),
            "n_gold_in_db": len(case.gold_article_ids) - len(missing) if available is not None else None,
            "db_membership_checked": available is not None,
            "missing_gold_article_ids": "|".join(missing),
            "candidate_chunk_count": len(candidates),
            "before_article_count": len(before_articles),
            "after_article_count": len(after_articles),
            "before_first_gold_rank": before_rank,
            "after_first_gold_rank": after_rank,
            "rank_change_positive_is_improvement": rank_change,
            "rank_status": _rank_status(before_rank, after_rank),
            "baseline_group": baseline_group(before_rank),
            "rank_outcome": _rank_outcome(before_rank, after_rank),
            "before_top1_article_id": article_id(before_articles[0]) if before_articles else None,
            "after_top1_article_id": article_id(after_articles[0]) if after_articles else None,
            "retrieval_ms": round(retrieval_ms, 3),
            "rerank_ms": round(rerank_ms, 3),
            "total_ms": round(retrieval_ms + rerank_ms, 3),
        }
        details.append(detail)
        rankings.append({
            "question_id": case.question_id,
            "question": case.question,
            "gold_article_ids": list(case.gold_article_ids),
            "missing_gold_article_ids": missing,
            "before_first_gold_rank": before_rank,
            "after_first_gold_rank": after_rank,
            "before": _public_ranking(before_articles),
            "after": _public_ranking(after_articles),
        })

    result_metadata = dict(metadata or {})
    result_metadata.update({
        "question_count": len(cases),
        "candidate_k": candidate_k,
        "min_score": min_score,
        "db_membership_checked": available is not None,
        "available_article_count": len(available) if available is not None else None,
        "questions_with_missing_gold": sum(bool(row["missing_gold_article_ids"]) for row in details),
        "missing_gold_url_count": sum(
            len([url for url in row["missing_gold_article_ids"].split("|") if url])
            for row in details
        ),
    })
    return {
        "metadata": result_metadata,
        "metrics": compare_metrics(details),
        "effectiveness": effectiveness_from_detail(details),
        "detail": details,
        "rankings": rankings,
    }


def _write_csv(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    if not rows:
        raise ValueError(f"빈 CSV를 만들지 않습니다: {path}")
    fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _format_metric(value: Any, signed: bool = False) -> str:
    number = float(value)
    return f"{number:+.4f}" if signed else f"{number:.4f}"


def build_summary(result: Mapping[str, Any]) -> str:
    metadata = result["metadata"]
    detail = result["detail"]
    metric_rows = {row["method"]: row for row in result["metrics"]}
    lines = [
        "# VeriFive 검색 결과 재정렬 적용 전후 비교",
        "",
        "## 실행 조건",
        "",
        f"- 실행 시각: {metadata.get('run_started_at', '미기록')}",
        f"- 재정렬 모델: {metadata.get('reranker_model', '미기록')}",
        f"- 모델 revision: {metadata.get('reranker_revision', '미기록')}",
        f"- 실행 장치: {metadata.get('reranker_device', '미기록')}",
        f"- 평가 문항: {len(detail)}개",
        f"- 후보 청크: 질문당 최대 {metadata.get('candidate_k')}개",
        f"- 기존 검색 최소 점수: {metadata.get('min_score')}",
        "- 비교 방식: 동일한 pgvector 후보를 기존 순서와 Cross-Encoder 순서로 정렬한 뒤 기사 중복 제거",
        "- DB에 없는 정답 URL이 있어도 해당 문항을 지표 분모에서 제외하지 않음",
        "",
        "## 검색 성능 비교표",
        "",
        "| 지표 | 적용 전 | 적용 후 | 변화(후-전) |",
        "| --- | ---: | ---: | ---: |",
    ]
    for name in METRIC_NAMES:
        lines.append(
            f"| {name} | {_format_metric(metric_rows['before'][name])} "
            f"| {_format_metric(metric_rows['after'][name])} "
            f"| {_format_metric(metric_rows['delta(after-before)'][name], signed=True)} |"
        )

    retrieval_values = [float(row["retrieval_ms"]) for row in detail]
    rerank_values = [float(row["rerank_ms"]) for row in detail]
    lines.extend([
        "",
        "## 처리 시간",
        "",
        f"- 기존 검색 평균: {sum(retrieval_values) / len(retrieval_values):.1f} ms",
        f"- 재정렬 평균: {sum(rerank_values) / len(rerank_values):.1f} ms",
        "- 모델 최초 적재 시간은 `reranker_load_ms`에 별도 기록하며 위 평균에 포함하지 않음",
        "",
        "## 문항별 첫 정답 기사 순위",
        "",
        "순위 변화는 양수일 때 정답이 위로 이동한 것이다.",
        "",
        "| 문항 | 적용 전 | 적용 후 | 순위 변화 | 상태 |",
        "| --- | ---: | ---: | ---: | --- |",
    ])
    for row in detail:
        change = row["rank_change_positive_is_improvement"]
        lines.append(
            f"| {row['question_id']} | {row['before_first_gold_rank'] or '미검색'} "
            f"| {row['after_first_gold_rank'] or '미검색'} "
            f"| {change if change is not None else '-'} | {row['rank_status']} |"
        )

    missing_rows = [row for row in detail if row["missing_gold_article_ids"]]
    lines.extend(["", "## DB 정답 누락 확인", ""])
    if not metadata.get("db_membership_checked"):
        lines.append("DB 전체 기사 목록을 확인하지 않았으므로 정답 URL 존재 여부는 미검증이다.")
    elif not missing_rows:
        lines.append("모든 정답 URL이 평가 시점의 검색 대상 DB에 존재했다.")
    else:
        for row in missing_rows:
            lines.append(
                f"- {row['question_id']}: {row['missing_gold_article_ids'].replace('|', ', ')}"
            )
    lines.extend([
        "",
        "원시 순위는 `reranking_rankings.jsonl`, 문항별 수치는 `reranking_detail.csv`에 저장했다.",
        "",
    ])
    return "\n".join(lines)


def save_evaluation_results(result: Mapping[str, Any], output_dir: str | Path) -> dict[str, Path]:
    """비교표·문항별 결과·전체 순위·요약을 저장한다."""
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    paths = {
        "metrics": output / "reranking_metrics.csv",
        "detail": output / "reranking_detail.csv",
        "rankings": output / "reranking_rankings.jsonl",
        "summary": output / "reranking_summary.md",
        "by_baseline": output / "reranking_by_baseline.csv",
        "effectiveness": output / "reranking_effectiveness.md",
    }
    _write_csv(paths["metrics"], result["metrics"])
    _write_csv(paths["detail"], result["detail"])
    _write_csv(paths["by_baseline"], result["effectiveness"]["groups"])
    with paths["rankings"].open("w", encoding="utf-8") as handle:
        for row in result["rankings"]:
            handle.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    paths["summary"].write_text(build_summary(result), encoding="utf-8")
    paths["effectiveness"].write_text(
        build_effectiveness_summary(result["effectiveness"]),
        encoding="utf-8",
    )
    return paths
