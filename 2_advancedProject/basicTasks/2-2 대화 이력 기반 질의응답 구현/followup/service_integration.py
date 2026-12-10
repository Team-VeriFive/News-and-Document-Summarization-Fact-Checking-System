"""기존 VeriFive 1회성 질문 처리와 세션별 대화 메모리를 연결한다.

원본 노트북의 _answer_question()은 answer_fn 클로저로 감싸서 주입한다.
이 모듈은 검색·RAG 자체를 바꾸지 않고 질문 재작성과 이력 저장만 담당한다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from .conversation_memory import SessionStore, Turn
from .query_rewriter import LLMFn, RewriteResult, rewrite


@dataclass
class ServiceAnswer:
    """기존 서비스 응답에서 대화 이력에 필요한 값을 분리한 결과."""

    answer: str
    retrieved_doc_ids: list[str] = field(default_factory=list)
    payload: Any = None


@dataclass
class ConversationOutcome:
    """UI에 전달할 대화 메타데이터와 기존 서비스 응답."""

    original_question: str
    search_query: str
    is_followup: bool = False
    used_fallback: bool = False
    needs_clarification: bool = False
    clarification_question: str = ""
    answer: str = ""
    retrieved_doc_ids: list[str] = field(default_factory=list)
    payload: Any = None
    note: str = ""

    @classmethod
    def from_rewrite(cls, result: RewriteResult) -> "ConversationOutcome":
        return cls(
            original_question=result.original_question,
            search_query=result.search_query,
            is_followup=result.is_followup,
            used_fallback=result.used_fallback,
            needs_clarification=result.needs_clarification,
            clarification_question=result.clarification_question,
            note=result.note,
        )


AnswerFn = Callable[[str], ServiceAnswer]


def validate_session_id(value: str) -> str:
    """HTTP·작업 큐·메모리 저장소가 공통으로 사용할 세션 ID를 검증한다."""
    session_id = str(value or "").strip()
    if not session_id:
        raise ValueError("session_id가 비어 있습니다")
    if len(session_id) > 128:
        raise ValueError("session_id는 128자 이하여야 합니다")
    return session_id


class ConversationRuntime:
    """session_id 단위로 질문 재작성 → 기존 답변 → 이력 저장을 실행한다."""

    def __init__(self, store: SessionStore | None = None) -> None:
        self.store = store or SessionStore(max_turns=5)

    @staticmethod
    def _session_id(value: str) -> str:
        return validate_session_id(value)

    def prepare(
        self,
        session_id: str,
        question: str,
        llm_fn: LLMFn | None = None,
    ) -> RewriteResult:
        """기사 수집 전에 원문 질문을 독립형 검색 질문으로 준비한다."""
        session_id = self._session_id(session_id)
        return rewrite(question, self.store.get(session_id), llm_fn=llm_fn)

    def ask(
        self,
        session_id: str,
        question: str,
        answer_fn: AnswerFn,
        llm_fn: LLMFn | None = None,
    ) -> ConversationOutcome:
        """되묻기는 검색 없이 반환하고, 정상 답변만 같은 세션에 저장한다."""
        session_id = self._session_id(session_id)
        rewritten = self.prepare(session_id, question, llm_fn=llm_fn)
        outcome = ConversationOutcome.from_rewrite(rewritten)
        if rewritten.needs_clarification:
            return outcome

        answered = answer_fn(rewritten.search_query)
        if not isinstance(answered, ServiceAnswer):
            raise TypeError("answer_fn은 ServiceAnswer를 반환해야 합니다")

        doc_ids = list(dict.fromkeys(
            str(doc_id).strip() for doc_id in answered.retrieved_doc_ids if str(doc_id).strip()
        ))
        self.store.get(session_id).add_turn(Turn(
            user_question=rewritten.original_question,
            standalone_question=rewritten.search_query,
            answer=answered.answer,
            retrieved_doc_ids=doc_ids,
        ))
        outcome.answer = answered.answer
        outcome.retrieved_doc_ids = doc_ids
        outcome.payload = answered.payload
        return outcome

    def reset(self, session_id: str) -> None:
        self.store.reset(self._session_id(session_id))


def rag_generator_llm(generator: Any) -> LLMFn:
    """기존 RAGGenerator._generate를 재작성용 llm_fn으로 변환한다."""

    def generate(prompt: str) -> str:
        raw, _ = generator._generate([{"role": "user", "content": prompt}])
        return raw

    return generate
