"""후속 질문 재작성, 주제 전환 감지, 되묻기 판단.

LLM 비의존 설계: llm_fn은 "프롬프트 문자열 -> 응답 문자열" 함수면 된다.
재작성은 검색·답변 생성 전에 수행하며 temperature=0을 권장한다.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Callable

from .conversation_memory import ConversationMemory

LLMFn = Callable[[str], str]

PROMPT_TEMPLATE = """당신은 검색 질의 재작성기입니다.
아래 대화 이력과 마지막 질문을 참고하여, 이력 없이도 의미가 완전히 전달되는
독립적인 검색 질문 하나로 바꿔 쓰세요.

규칙:
- 생략된 주어, 대명사, 지시어("그거", "그럼", "아까 말한 것")를 구체적인 명사로 복원할 것
- 이미 독립적인 질문이면 그대로 출력할 것
- 이력과 무관한 새 주제의 질문이면 이력을 무시하고 그대로 출력할 것
- 새로운 정보를 추가하거나 질문에 답변하지 말 것
- 질문이 너무 모호해서 재작성이 불가능하면 되묻기 질문을 만들 것

반드시 아래 JSON 형식으로만 출력하세요:
{{
  "standalone_question": "재작성된 독립형 질문",
  "is_followup": true 또는 false (이전 대화에 의존하는 후속 질문인가),
  "needs_clarification": true 또는 false (되묻기가 필요한가),
  "clarification_question": "needs_clarification이 true일 때만 되묻기 문장, 아니면 빈 문자열"
}}

[대화 이력]
{history}

[마지막 질문]
{question}"""


@dataclass
class RewriteResult:
    original_question: str
    standalone_question: str
    is_followup: bool = False
    needs_clarification: bool = False
    clarification_question: str = ""
    used_fallback: bool = False
    note: str = ""

    @property
    def search_query(self) -> str:
        """검색 엔진에 실제로 넣을 질의."""
        return self.standalone_question


def _extract_json(text: str) -> dict:
    """LLM 응답에서 JSON 객체만 뽑는다. ```json 펜스를 허용한다."""
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        raise ValueError("응답에서 JSON 객체를 찾지 못했습니다")
    return json.loads(match.group(0))


def _looks_broken(original: str, rewritten: str) -> bool:
    """비어 있거나 비정상적으로 긴 재작성을 폼백 대상으로 판정한다."""
    if not rewritten.strip():
        return True
    return len(rewritten) > max(60, len(original) * 6)


_AMBIGUOUS_REFERENCE = re.compile(
    r"(?:그|이|저|해당)\s*(?:회사|기업|기관|사람|단체|나라|국가|지역|사건|기사|문서|제품|서비스)"
    r"(?=(?:의|은|는|이|가|을|를|에|에서|으로|로|와|과|도|만|부터|까지)?(?:\s|$|[.,?!]))"
    r"|(?:그거|그것|그건|이거|이것|이건|저거|저것|저건)(?=\s|$|[.,?!])"
)


def _new_session_clarification(question: str) -> str:
    if re.search(r"(?:그|이|저|해당)\s*(?:회사|기업)", question):
        return "어떤 회사를 말씀하시는 건가요? 회사명을 알려주시면 관련 근거를 찾아 답변해 드릴게요."
    if re.search(r"(?:그|이|저|해당)\s*(?:사람)", question):
        return "어떤 인물을 말씀하시는 건가요? 이름을 알려주시면 관련 근거를 찾아 답변해 드릴게요."
    return "어떤 대상이나 사건을 말씀하시는지 조금 더 구체적으로 알려주시겠어요?"


def rewrite(
    question: str,
    memory: ConversationMemory | None = None,
    llm_fn: LLMFn | None = None,
) -> RewriteResult:
    question = question.strip()
    if not question:
        raise ValueError("질문이 비어 있습니다")

    has_history = memory is not None and bool(memory.turns)
    if not has_history:
        if _AMBIGUOUS_REFERENCE.search(question):
            return RewriteResult(
                question,
                question,
                needs_clarification=True,
                clarification_question=_new_session_clarification(question),
                note="이력 없음 — 지시 대상이 불명확해 검색 전에 되묻기",
            )
        return RewriteResult(question, question, note="이력 없음 — 원문 통과")
    if llm_fn is None:
        return RewriteResult(
            question,
            question,
            used_fallback=True,
            note="LLM 미설정 — 원문 통과(후속 질문이면 검색 품질이 떨어질 수 있음)",
        )

    prompt = PROMPT_TEMPLATE.format(history=memory.history_text(), question=question)
    try:
        data = _extract_json(llm_fn(prompt))
    except Exception as exc:
        return RewriteResult(
            question,
            question,
            used_fallback=True,
            note=f"LLM 호출 또는 출력 파싱 실패: {exc}",
        )

    standalone = str(data.get("standalone_question", "")).strip()
    needs_clarification = bool(data.get("needs_clarification", False))

    if needs_clarification:
        return RewriteResult(
            question,
            standalone or question,
            is_followup=True,
            needs_clarification=True,
            clarification_question=str(data.get("clarification_question", "")).strip(),
            note="모호한 질문 — 검색 전에 되묻기",
        )

    if _looks_broken(question, standalone):
        return RewriteResult(
            question,
            question,
            used_fallback=True,
            note=f"재작성 결과 검증 실패 — 원문 폼백 (LLM 출력: {standalone!r})",
        )

    return RewriteResult(
        question,
        standalone,
        # 모델 플래그와 무관하게 이력을 이용해 실제 문장이 바뀐 경우는
        # 후속 질문으로 기록한다. 새 주제를 원문 그대로 통과한 경우는 제외한다.
        is_followup=bool(data.get("is_followup", False)) or standalone != question,
        note="재작성 완료" if standalone != question else "독립형 질문 — 원문 유지",
    )
