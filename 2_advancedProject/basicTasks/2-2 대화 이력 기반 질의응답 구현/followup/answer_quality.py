"""실측에서 확인된 검색어·답변 완결성·근거 부족 상태 오류를 보정한다."""

from __future__ import annotations

import re
from typing import Any, Callable

QUERY_LANGUAGE_PROMPT = """

[검색어 언어 검증]
- 한국어 질문에는 반드시 한국어 검색어만 출력하세요. 중국어·일본어 등 다른 언어로 바꾸지 마세요.
- 지시 대상이 불명확한 질문은 임의의 회사나 인물을 만들지 마세요."""

ANSWER_COMPLETENESS_PROMPT = """

[답변 초점 및 완결성]
- 전망·평가·분석을 묻는 질문에는 근거에 있는 목표주가·투자의견·실적 추정치·예상 시기·분석 주체를 우선 답하세요. 주주환원이나 배경 설명만으로 직접 답을 대신하지 마세요.
- 여러 근거에 공통으로 등장하는 핵심 수치와 조건이 질문과 직접 관련되면 한 번 이상 명시하세요.
- 단순 정보 질문에 직접 답할 관련 근거가 없으면 확인된 배경을 나열하거나 무관한 기사를 인용하지 말고 정확히 "근거 부족: 제공된 문서만으로는 답할 수 없습니다."라고만 답하세요.
- 질문과 무관한 기사는 주장 확인 여부와 관계없이 인용하지 마세요."""

_HANGUL = re.compile(r"[가-힣]")
_CITATION = re.compile(r"\[근거\s+[1-9]\d*\]")
_REFUSAL = re.compile(r"확인되지 않|단정할 수 없|답할 수 없|제공된 문서만으로는")
_CONTRAST = re.compile(r"다만|하지만|반면|그러나")
_WORD = re.compile(r"[가-힣A-Za-z0-9]+")
_FORECAST_QUERY = re.compile(r"전망|평가|분석")
_FINANCE_QUERY = re.compile(r"주가|증권|투자|실적")
_TARGET_PRICE = re.compile(r"목표\s*(?:주가|가)")
_ESTIMATE_REVISION = re.compile(r"하향|상향")
_ESTIMATE_VALUE = re.compile(r"추정치|전망치")


def guarded_search_plan(
    build_plan: Callable[[str, dict, Any], dict],
    question_text: str,
    config: dict,
    generator: Any,
) -> dict:
    """한국어 질문에서 비한국어 검색어가 나오면 원문 기반 검색으로 되돌린다."""
    plan = build_plan(question_text, config, generator)
    if not _HANGUL.search(question_text):
        return plan

    queries = [
        str(query).strip()
        for query in plan.get("queries", [])
        if _HANGUL.search(str(query))
    ][: config["max_queries"]]
    if not queries:
        queries = [question_text.strip()]

    keywords, seen = [], set()
    for query in queries:
        for word in _WORD.findall(query):
            key = word.casefold()
            if len(key) < 2 or key in seen:
                continue
            seen.add(key)
            keywords.append(word)
            if len(keywords) >= config["max_keywords"]:
                break
        if len(keywords) >= config["max_keywords"]:
            break

    return {**plan, "queries": queries, "keywords": keywords}


def is_insufficient_answer(answer: str, sentinel: str) -> bool:
    """모든 문장이 확인 불가 설명이면 실제 근거 부족으로 판정한다."""
    answer = str(answer or "").strip()
    if not answer:
        return False
    if answer == sentinel:
        return True
    lines = [line.strip() for line in answer.splitlines() if line.strip()]
    return bool(lines) and all(
        _REFUSAL.search(_CITATION.sub("", line)) and not _CONTRAST.search(line)
        for line in lines
    )


def _has_estimate_revision(text: str) -> bool:
    return bool(_ESTIMATE_REVISION.search(text) and _ESTIMATE_VALUE.search(text))


def _evidence_sentences(sources: list[dict]) -> list[tuple[int, int, str]]:
    """공개 출처의 문장을 원문 그대로 반환한다."""
    evidence = []
    for source in sources:
        number = source.get("number")
        if not isinstance(number, int):
            continue
        for snippet in source.get("snippets", []):
            sentences = re.split(r"(?<=[.!?])\s+|[\r\n]+", str(snippet))
            for order, sentence in enumerate(sentences):
                sentence = " ".join(sentence.split()).strip()
                if sentence:
                    evidence.append((number, order, sentence))
    return evidence


def supplement_forecast_answer(rag: dict) -> dict:
    """금융 전망 답변에서 빠진 핵심 수치를 출처 문장 그대로 보완한다.

    모델에게 한 번 더 생성을 맡기지 않으므로 보완 과정에서 새 사실이나 수치를
    만들지 않는다. 실제 근거에 없는 정보는 추가하지 않는다. RAG 결과와
    공개 UI 응답의 서로 다른 상태·출처 형식을 모두 지원한다.
    """
    answer = str(rag.get("answer", "")).strip()
    question = str(rag.get("question", ""))
    if (
        not answer
        or rag.get("insufficient_evidence")
        or rag.get("insufficient")
        or not _FORECAST_QUERY.search(question)
        or not _FINANCE_QUERY.search(question)
    ):
        return rag

    checks = {
        "target_price": lambda text: bool(_TARGET_PRICE.search(text)),
        "estimate_revision": _has_estimate_revision,
    }
    missing = {name for name, present in checks.items() if not present(answer)}
    if not missing:
        return rag

    evidence = _evidence_sentences(rag.get("sources", []))
    selected = []
    while missing:
        candidates = []
        for item in evidence:
            number, order, sentence = item
            covered = {name for name in missing if checks[name](sentence)}
            if covered and sentence not in [row[2] for row in selected]:
                candidates.append((-len(covered), number, order, item, covered))
        if not candidates:
            break
        *_, item, covered = sorted(candidates)[0]
        selected.append(item)
        missing -= covered

    if not selected:
        return rag
    supplements = [
        f"{_CITATION.sub('', sentence).strip()} [근거 {number}]"
        for number, _, sentence in selected
    ]
    rag["answer"] = answer + "\n" + "\n".join(supplements)
    if isinstance(rag.get("answer_lines"), list):
        rag["answer_lines"].extend({
            "text": _CITATION.sub("", sentence).strip(),
            "cites": [number],
        } for number, _, sentence in selected)
    rag["forecast_evidence_supplemented"] = True
    validation = rag.get("validation")
    if isinstance(validation, dict):
        validation["checked_lines"] = len(rag["answer"].splitlines())
    return rag


def normalize_rag_result(rag: dict, sentinel: str) -> dict:
    """답변 완결성을 보완하고 근거 부족 상태를 일관되게 기록한다."""
    rag = supplement_forecast_answer(rag)
    if not rag.get("insufficient_evidence") and is_insufficient_answer(
        rag.get("answer", ""), sentinel
    ):
        rag["insufficient_evidence"] = True
    return rag
