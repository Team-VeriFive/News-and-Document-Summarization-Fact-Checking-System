"""노트북 서비스의 작업 처리 경로에 대화 세션을 연결한다.

검색·RAG·UI 변환·사실 판정은 기존 노트북 함수를 콜백으로 받아 재사용한다.
이 모듈은 후속 질문 재작성, DB/실시간 답변의 동일 질의 사용, 되묻기 분기,
대화 메타데이터 추가만 담당하므로 통째 ipynb를 수정할 필요가 없다.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable, Mapping, MutableMapping

from .answer_quality import normalize_rag_result, supplement_forecast_answer
from .query_rewriter import LLMFn
from .service_integration import (
    ConversationRuntime,
    ServiceAnswer,
    validate_session_id,
)


@dataclass
class ConversationJobRunner:
    """기존 서비스 함수들을 조합해 세션 단위 질문 작업을 실행한다."""

    jobs: MutableMapping[str, dict[str, Any]]
    set_state: Callable[..., None]
    answer_question: Callable[[str, str, bool], tuple]
    to_ui_payload: Callable[..., dict[str, Any]]
    judge_claim: Callable[..., Any]
    runtime: ConversationRuntime
    rewrite_llm: LLMFn
    answer_db_only: Callable[[str], tuple] | None = None
    db_only_payload: Callable[..., dict[str, Any]] | None = None
    save_answer: Callable[[str, dict[str, Any]], None] | None = None
    clock: Callable[[], float] = time.perf_counter
    insufficient_sentinel: str = "근거 부족: 제공된 문서만으로는 답할 수 없습니다."

    @classmethod
    def from_namespace(
        cls,
        namespace: Mapping[str, Any],
        *,
        runtime: ConversationRuntime,
        rewrite_llm: LLMFn,
    ) -> "ConversationJobRunner":
        """노트북 전역에서 필요한 기존 함수만 명시적으로 가져와 연결한다."""
        return cls(
            jobs=namespace["jobs"],
            set_state=namespace["_set"],
            answer_question=namespace["_answer_question"],
            answer_db_only=namespace.get("_answer_db_only"),
            to_ui_payload=namespace["_to_ui_payload"],
            db_only_payload=namespace.get("_db_only_payload"),
            judge_claim=namespace["_judge_claim"],
            runtime=runtime,
            rewrite_llm=rewrite_llm,
            save_answer=namespace.get("save_answer"),
            insufficient_sentinel=namespace.get(
                "INSUFFICIENT", "근거 부족: 제공된 문서만으로는 답할 수 없습니다."
            ),
        )

    def run(
        self,
        job_id: str,
        text: str,
        compare: bool,
        session_id: str,
    ) -> dict[str, Any]:
        """재작성 → 기존 수집·RAG → 이력 저장 → 기존 UI 응답을 수행한다."""
        session_id = validate_session_id(session_id)
        started = self.clock()
        self.set_state(job_id, status="running", percent=2, stage="대화 맥락 확인 중")

        def answer_fn(search_query: str) -> ServiceAnswer:
            # DB 전용 비교와 실시간 수집 답변이 서로 다른 질의를 쓰지 않도록 한다.
            db_rag = db_retrieved = None
            if self.jobs[job_id].get("compare_db"):
                if not self.answer_db_only or not self.db_only_payload:
                    raise RuntimeError("현재 서비스는 DB 전용 비교를 지원하지 않습니다.")
                self.set_state(
                    job_id,
                    percent=3,
                    stage="DB 보관 기사만으로 답변 생성 중",
                )
                db_rag, db_retrieved = self.answer_db_only(search_query)

            rag, retrieved, plain, info = self.answer_question(
                job_id, search_query, compare
            )
            rag = normalize_rag_result(rag, self.insufficient_sentinel)
            return ServiceAnswer(
                answer=rag.get("answer", ""),
                retrieved_doc_ids=info.get("article_ids", []),
                payload=(rag, retrieved, plain, info, db_rag, db_retrieved),
            )

        outcome = self.runtime.ask(
            session_id=session_id,
            question=text,
            answer_fn=answer_fn,
            llm_fn=self.rewrite_llm,
        )
        conversation = {
            "original_question": outcome.original_question,
            "search_query": outcome.search_query,
            "is_followup": outcome.is_followup,
            "used_fallback": outcome.used_fallback,
            "needs_clarification": outcome.needs_clarification,
            "note": outcome.note,
            "turn_count": len(self.runtime.store.get(session_id).turns),
        }

        if outcome.needs_clarification:
            result = self._clarification_result(
                outcome=outcome,
                conversation=conversation,
                elapsed_ms=(self.clock() - started) * 1000,
            )
            self.set_state(
                job_id,
                status="done",
                percent=100,
                stage="확인 질문 생성 완료",
                result=result,
            )
            return result

        rag, retrieved, plain, info, db_rag, db_retrieved = outcome.payload
        result = self.to_ui_payload(
            rag,
            retrieved,
            plain,
            (self.clock() - started) * 1000,
            info,
        )
        # 공개 UI 조립 시 복원되는 출처 문장까지 사용해 누락된 전망 근거를 보완한다.
        result = supplement_forecast_answer(result)
        result["original_question"] = outcome.original_question
        result["search_query"] = outcome.search_query
        result["needs_clarification"] = False
        result["conversation"] = conversation
        if db_rag is not None:
            result["db_only"] = self.db_only_payload(db_rag, db_retrieved)

        self.set_state(job_id, percent=98, stage="사실 여부 판정 중")
        result["claim_verdict"] = self.judge_claim(outcome.search_query, rag, result)
        if self.save_answer:
            self.save_answer(outcome.original_question, result)
        self.set_state(
            job_id,
            status="done",
            percent=100,
            stage="완료",
            result=result,
        )
        return result

    @staticmethod
    def _clarification_result(
        *,
        outcome: Any,
        conversation: dict[str, Any],
        elapsed_ms: float,
    ) -> dict[str, Any]:
        """검색·RAG·사실 판정 없이 반환할 되묻기 전용 기존 UI 응답."""
        clarification = outcome.clarification_question or (
            "어떤 대상이나 사건을 말씀하시는지 조금 더 구체적으로 알려주시겠어요?"
        )
        return {
            "question": outcome.original_question,
            "original_question": outcome.original_question,
            "search_query": outcome.search_query,
            "answer": clarification,
            "answer_lines": [{"text": clarification, "cites": []}],
            "insufficient": False,
            "insufficient_reason": "",
            "sources": [],
            "source_count": 0,
            "chunk_count": 0,
            "keywords": [],
            "queries": [],
            "related_found": 0,
            "validation": {"ok": True, "errors": [], "checked_lines": 0},
            "generation_ms": None,
            "total_ms": round(elapsed_ms, 1),
            "model": None,
            "truncated": False,
            "plain_answer": None,
            "claim_verdict": None,
            "needs_clarification": True,
            "conversation": conversation,
        }


def resolve_session_id(requested: str | None, fallback: str) -> str:
    """신규 클라이언트는 요청 세션을, 구버전은 작업별 독립 세션을 사용한다."""
    return validate_session_id(str(requested or "").strip() or fallback)
