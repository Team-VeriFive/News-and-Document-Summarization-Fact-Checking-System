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


def normalize_rag_result(rag: dict, sentinel: str) -> dict:
    """모델이 정해진 문구를 바꿔 답핵도 UI 상태가 근거 부족에서 벗어나지 않게 한다."""
    if not rag.get("insufficient_evidence") and is_insufficient_answer(
        rag.get("answer", ""), sentinel
    ):
        rag["insufficient_evidence"] = True
    return rag
