# CELL 9. 질문 → 관련 기사 수집 (collect_articles 정의)
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
from ..database import DATABASE
from .config import RELATED_NEWS_CONFIG
from .related import collect_naver_related_articles

def collect_articles(question, known_urls, generator):
    """질문 한 건에 대해 LLM 검색어 생성 후 네이버 관련 기사 수집을 실행하고 결과 dict를 반환한다."""
    question = question.strip()
    # 변경: 질문을 기록용으로 DB에 저장합니다. (question_id는 DB 자동 번호, dataset_id는 비움)
    # 저장이 실패해도 기사 수집은 계속합니다. DATABASE는 CELL 2에서 생성합니다.
    try:
        with DATABASE.connect() as conn, conn.cursor() as cur:
            cur.execute("INSERT INTO evaluation.questions (question_text) VALUES (%s)", (question,))
    except Exception as exc:
        print(f"질문 DB 저장 실패: {exc}")
    return collect_naver_related_articles(
        question_text=question,
        config=RELATED_NEWS_CONFIG,
        known_urls=known_urls,
        generator=generator,
    )
