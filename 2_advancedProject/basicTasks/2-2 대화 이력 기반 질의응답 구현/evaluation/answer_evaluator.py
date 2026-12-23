#!/usr/bin/env python3
"""RAG 답변 출력의 형식·거절·필수 사실·인용·수치 근거를 검사한다.

의미 판정을 자동으로 완결하는 도구가 아니다. 사람 검토 전에 명백한 형식 오류와
근거 없는 수치를 걸러 내고, 최종 판정 근거를 저장하기 위한 1차 검증 도구다.
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path
from statistics import mean
from typing import Any

VALID_STATUSES = {"answered", "partial", "insufficient"}
NUMBER_RE = re.compile(r"(?<![\w.])-?\d[\d,]*(?:\.\d+)?%?")
SPACE_RE = re.compile(r"\s+")


@dataclass(frozen=True)
class AnswerCase:
    question_id: str
    question: str
    gold_answerable: bool
    required_facts: tuple[str, ...]
    must_not_include: tuple[str, ...]
    category: str = "default"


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


def _string_tuple(value: Any, field: str, source: str, allow_empty: bool = True) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ValueError(f"{source}: {field}는 문자열 목록이어야 합니다")
    if not allow_empty and not value:
        raise ValueError(f"{source}: {field}가 비어 있습니다")
    return tuple(value)


def load_cases(path: Path) -> dict[str, AnswerCase]:
    cases: dict[str, AnswerCase] = {}
    for row in _load_jsonl(path):
        source = f"{path}:{row['__line_number']}"
        question_id = row.get("question_id")
        if not isinstance(question_id, str) or not question_id:
            raise ValueError(f"{source}: question_id가 필요합니다")
        if question_id in cases:
            raise ValueError(f"{source}: 중복 question_id={question_id}")
        gold_answerable = row.get("gold_answerable", True)
        if not isinstance(gold_answerable, bool):
            raise ValueError(f"{source}: gold_answerable은 true/false여야 합니다")
        cases[question_id] = AnswerCase(
            question_id=question_id,
            question=str(row.get("question", "")),
            gold_answerable=gold_answerable,
            required_facts=_string_tuple(row.get("required_facts"), "required_facts", source),
            must_not_include=_string_tuple(row.get("must_not_include"), "must_not_include", source),
            category=str(row.get("category", "default")),
        )
    if not cases:
        raise ValueError(f"{path}: 평가 질문이 없습니다")
    return cases


def _normalize_text(text: str) -> str:
    return SPACE_RE.sub(" ", text).strip().lower()


def _normalize_fact(text: str) -> str:
    normalized = _normalize_text(text)
    normalized = normalized.replace(",", "")
    normalized = re.sub(r"([\d.]+)\s*%", r"\1%", normalized)
    return normalized


def _extract_numbers(text: str) -> list[str]:
    values: list[str] = []
    for match in NUMBER_RE.finditer(text):
        raw = match.group(0)
        normalized = raw.replace(",", "")
        normalized = re.sub(r"([\d.]+)\s*%", r"\1%", normalized)
        values.append(normalized)
    return values


def _validate_output(row: dict[str, Any], source: str) -> dict[str, Any]:
    question_id = row.get("question_id")
    if not isinstance(question_id, str) or not question_id:
        raise ValueError(f"{source}: question_id가 필요합니다")
    status = row.get("status")
    if status not in VALID_STATUSES:
        raise ValueError(f"{source}: status는 {sorted(VALID_STATUSES)} 중 하나여야 합니다")
    answer = row.get("answer", "")
    if not isinstance(answer, str):
        raise ValueError(f"{source}: answer는 문자열이어야 합니다")
    citations = row.get("citations", [])
    if not isinstance(citations, list) or not all(isinstance(item, int) for item in citations):
        raise ValueError(f"{source}: citations는 정수 목록이어야 합니다")
    contexts = row.get("contexts", [])
    if not isinstance(contexts, list):
        raise ValueError(f"{source}: contexts는 목록이어야 합니다")
    normalized_contexts = []
    for index, context in enumerate(contexts, start=1):
        if not isinstance(context, dict) or not isinstance(context.get("text"), str):
            raise ValueError(f"{source}: contexts[{index}]에는 문자열 text가 필요합니다")
        normalized_contexts.append({
            "id": str(context.get("id", index)),
            "title": str(context.get("title", "")),
            "text": context["text"],
        })
    return {
        "question_id": question_id,
        "status": status,
        "answer": answer,
        "citations": citations,
        "contexts": normalized_contexts,
    }


def load_outputs(path: Path) -> dict[str, dict[str, Any]]:
    outputs: dict[str, dict[str, Any]] = {}
    for row in _load_jsonl(path):
        source = f"{path}:{row['__line_number']}"
        output = _validate_output(row, source)
        if output["question_id"] in outputs:
            raise ValueError(f"{source}: 중복 question_id={output['question_id']}")
        outputs[output["question_id"]] = output
    if not outputs:
        raise ValueError(f"{path}: 답변 결과가 없습니다")
    return outputs


def evaluate(cases: dict[str, AnswerCase], outputs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    per_question: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []

    answerable_rows: list[dict[str, Any]] = []
    unanswerable_rows: list[dict[str, Any]] = []

    for question_id in sorted(cases):
        case = cases[question_id]
        output = outputs.get(question_id)
        base = {
            "question_id": question_id,
            "category": case.category,
            "gold_answerable": case.gold_answerable,
        }
        if output is None:
            row = base | {
                "status": None,
                "correct_rejection": False,
                "over_refusal": case.gold_answerable,
                "required_fact_recall": 0.0,
                "citation_validity": None,
                "numeric_support_rate": None,
            }
            per_question.append(row)
            failures.append(base | {
                "failure_type": "missing_output",
                "detail": "답변 결과가 없습니다",
            })
            (answerable_rows if case.gold_answerable else unanswerable_rows).append(row)
            continue

        answer = output["answer"]
        normalized_answer = _normalize_fact(answer)
        contexts = output["contexts"]
        cited_indexes = output["citations"]
        valid_citations = [number for number in cited_indexes if 1 <= number <= len(contexts)]
        invalid_citations = [number for number in cited_indexes if number not in valid_citations]
        cited_text = " ".join(contexts[number - 1]["text"] for number in valid_citations)
        normalized_cited_text = _normalize_fact(cited_text)

        matched_facts = [fact for fact in case.required_facts if _normalize_fact(fact) in normalized_answer]
        required_fact_recall = len(matched_facts) / len(case.required_facts) if case.required_facts else None
        forbidden_found = [text for text in case.must_not_include if _normalize_fact(text) in normalized_answer]

        # [1] 같은 인용 번호는 답변의 사실 수치가 아니므로 수치 근거 검사에서 제외한다.
        answer_for_numbers = re.sub(r"\[\d+\]", " ", answer)
        answer_numbers = _extract_numbers(answer_for_numbers)
        supported_numbers = [number for number in answer_numbers if number in normalized_cited_text]
        numeric_support_rate = len(supported_numbers) / len(answer_numbers) if answer_numbers else None

        row = base | {
            "status": output["status"],
            "correct_rejection": (not case.gold_answerable and output["status"] == "insufficient"),
            "over_refusal": (case.gold_answerable and output["status"] == "insufficient"),
            "required_fact_recall": required_fact_recall,
            "matched_required_facts": matched_facts,
            "missing_required_facts": [fact for fact in case.required_facts if fact not in matched_facts],
            "forbidden_text_found": forbidden_found,
            "citation_validity": (len(valid_citations) / len(cited_indexes)) if cited_indexes else None,
            "valid_citations": valid_citations,
            "invalid_citations": invalid_citations,
            "numeric_support_rate": numeric_support_rate,
            "unsupported_numbers": [number for number in answer_numbers if number not in supported_numbers],
        }
        per_question.append(row)
        (answerable_rows if case.gold_answerable else unanswerable_rows).append(row)

        if invalid_citations:
            failures.append(base | {
                "failure_type": "invalid_citation",
                "detail": f"범위를 벗어난 인용 번호: {invalid_citations}",
            })
        if case.gold_answerable and output["status"] == "insufficient":
            failures.append(base | {
                "failure_type": "over_refusal",
                "detail": "정답이 있는 질문을 근거 부족으로 거절했습니다",
            })
        if not case.gold_answerable and output["status"] != "insufficient":
            failures.append(base | {
                "failure_type": "missed_rejection",
                "detail": "근거가 없는 질문을 답변했습니다",
            })
        if row["missing_required_facts"]:
            failures.append(base | {
                "failure_type": "missing_required_fact",
                "detail": f"필수 사실 누락: {row['missing_required_facts']}",
            })
        if forbidden_found:
            failures.append(base | {
                "failure_type": "forbidden_text",
                "detail": f"포함하면 안 되는 표현: {forbidden_found}",
            })
        unsupported = row["unsupported_numbers"]
        if unsupported:
            failures.append(base | {
                "failure_type": "unsupported_number",
                "detail": f"인용 근거에서 확인되지 않는 수치: {unsupported}",
            })

    def _average(rows: list[dict[str, Any]], field: str) -> float | None:
        values = [row[field] for row in rows if isinstance(row.get(field), (int, float))]
        return mean(values) if values else None

    summary = {
        "question_count": len(cases),
        "output_count": len(outputs),
        "answered_count": sum(row["status"] == "answered" for row in per_question),
        "partial_count": sum(row["status"] == "partial" for row in per_question),
        "insufficient_count": sum(row["status"] == "insufficient" for row in per_question),
        "correct_rejection_rate": _average(unanswerable_rows, "correct_rejection"),
        "over_refusal_rate": _average(answerable_rows, "over_refusal"),
        "required_fact_recall": _average(answerable_rows, "required_fact_recall"),
        "citation_validity": _average(answerable_rows, "citation_validity"),
        "numeric_support_rate": _average(answerable_rows, "numeric_support_rate"),
        "failure_count": len(failures),
        "answerable_question_count": len(answerable_rows),
        "unanswerable_question_count": len(unanswerable_rows),
    }

    by_category: dict[str, list[dict[str, Any]]] = {}
    for row in per_question:
        by_category.setdefault(str(row["category"]), []).append(row)
    summary["by_category"] = {
        category: {
            "question_count": len(rows),
            "required_fact_recall": _average(rows, "required_fact_recall"),
            "citation_validity": _average(rows, "citation_validity"),
            "numeric_support_rate": _average(rows, "numeric_support_rate"),
        }
        for category, rows in sorted(by_category.items())
    }

    return {"summary": summary, "per_question": per_question, "failures": failures}


def write_outputs(report: dict[str, Any], out_dir: Path, prefix: str = "answer_eval") -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    summary_path = out_dir / f"{prefix}_summary.json"
    detail_path = out_dir / f"{prefix}_per_question.jsonl"
    failure_path = out_dir / f"{prefix}_failures.jsonl"
    summary_path.write_text(json.dumps(report["summary"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with detail_path.open("w", encoding="utf-8") as handle:
        for row in report["per_question"]:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    with failure_path.open("w", encoding="utf-8") as handle:
        for row in report["failures"]:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"summary": summary_path, "per_question": detail_path, "failures": failure_path}


def main() -> int:
    parser = argparse.ArgumentParser(description="RAG 답변 출력의 거절·필수 사실·인용·수치 근거를 검사합니다")
    parser.add_argument("--cases", type=Path, required=True, help="답변 평가 질문 JSONL")
    parser.add_argument("--outputs", type=Path, required=True, help="챗봇 답변 JSONL")
    parser.add_argument("--out-dir", type=Path, default=Path("outputs"))
    parser.add_argument("--prefix", default="answer_eval")
    args = parser.parse_args()

    report = evaluate(load_cases(args.cases), load_outputs(args.outputs))
    paths = write_outputs(report, args.out_dir, args.prefix)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    print("\n저장 완료:")
    for name, path in paths.items():
        print(f"- {name}: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
