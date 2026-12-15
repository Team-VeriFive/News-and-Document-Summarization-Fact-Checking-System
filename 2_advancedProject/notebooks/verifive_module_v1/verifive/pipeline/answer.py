"""질문 응답 서비스. 노트북 cell 23의 _collect_evidence(), _answer_question(), 판정 호출(_run_job 일부).

근거 수집(캐시) → 검색 → RAG 답변(+일반 답변) → 주장 판정.
작업 큐·진행 상태 저장·UI 응답 형식은 표현 계층(api)이 맡는다.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

from ..domain import no_progress
from ..settings import AskConfig


@dataclass
class AnswerResult:
    """질문 한 건의 처리 결과."""
    rag: dict                     # AnswerGenerator.create_response() 결과
    retrieved: list               # 검색 결과
    plain: Optional[dict]         # 일반 LLM 답변 (compare=False면 None)
    info: dict                    # 근거 수집 정보 (EvidencePipeline.run() 결과 또는 캐시)
    elapsed_ms: float             # 판정 전까지 걸린 시간 (노트북 total_ms와 같은 기준)
    verdict: Optional[dict]       # 주장 판정 결과 (배지를 숨기면 None)


class AnswerService:
    """공개 인터페이스: answer(text, compare=False, on_progress) -> AnswerResult.

    pipeline: EvidencePipeline (run(text, qid, on_progress))
    searcher: Searcher. 노트북과 같이 search(text, top_k=, min_score=)로 호출하므로 min_score를 받는 검색기여야 한다
    generator: AnswerGenerator (create_response, create_plain_response)
    judge: 주장 판정기 (judge(text, rag, insufficient)) — rag.ClaimJudge
    config: AskConfig (생략하면 기본값)
    """

    def __init__(self, pipeline, searcher, generator, judge, config=None):
        self.__pipeline = pipeline
        self.__searcher = searcher
        self.__generator = generator
        self.__judge = judge
        self.__config = config if config is not None else AskConfig()
        # 질문별 수집 결과 캐시: {질문 ID: 수집 결과 요약}. 같은 질문이면 네이버 재수집·질문 재기록을 생략한다.
        self.__query_cache = {}

    @staticmethod
    def question_id(text):
        """공백 정리 + 대소문자 무시 → 같은 질문이면 같은 ID가 되어 캐시가 적중한다."""
        return " ".join(text.split()).casefold()

    def answer(self, text, compare=False, on_progress=no_progress):
        started = time.perf_counter()
        on_progress(2, "처리 시작")
        qid = self.question_id(text)

        info = self.__collect_evidence(text, qid, on_progress)

        # 누적 DB의 청크를 검색 (pgvector로 검색. 전체 벡터 불러오기·병합 없음)
        on_progress(80, "관련 구절 검색 중")
        retrieved = self.__searcher.search(
            text,
            top_k=self.__config.related_top_k,
            min_score=self.__config.related_min_score,
        )

        # 근거 기반 답변 (근거가 없으면 모델을 호출하지 않고 '근거 부족' 반환)
        on_progress(85, "근거 기반 답변 생성 중 (첫 실행은 모델 적재로 오래 걸릴 수 있습니다)")
        rag = self.__generator.create_response(text, retrieved)
        plain = None
        if compare:   # 비교 옵션이 켜져 있으면 근거 없는 일반 LLM 답변도 생성
            on_progress(95, "일반 LLM 답변 생성 중")
            plain = self.__generator.create_plain_response(text)
        elapsed_ms = (time.perf_counter() - started) * 1000

        on_progress(98, "사실 여부 판정 중")
        verdict = self.__judge.judge(text, rag, bool(rag.get("insufficient_evidence")))
        return AnswerResult(rag=rag, retrieved=retrieved, plain=plain, info=info,
                            elapsed_ms=elapsed_ms, verdict=verdict)

    def __collect_evidence(self, text, qid, on_progress):
        """캐시를 확인하고, 없으면 파이프라인으로 수집·저장한다."""
        if qid in self.__query_cache:                                   # 같은 질문을 다시 한 경우
            on_progress(50, "이전에 수집한 근거 기사를 재사용합니다")
            return self.__query_cache[qid]
        info = self.__pipeline.run(text, qid, on_progress=on_progress)
        self.__query_cache[qid] = info                                  # 다음 같은 질문을 위해 캐시
        return info
