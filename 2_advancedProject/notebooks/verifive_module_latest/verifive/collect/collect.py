from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
from ..database import DATABASE
from .config import RELATED_NEWS_CONFIG
from .related import collect_naver_related_articles

def collect_articles(question, known_urls, generator):
    question = question.strip()
    question_id = None
    try:
        with DATABASE.connect() as conn, conn.cursor() as cur: # DB에 연동
            # DB의 컬럼명은 public_id → RETURNING도 public_id
            cur.execute(
                "INSERT INTO evaluation.questions (question_text) VALUES (%s) RETURNING public_id", # INSERT INTO = DB에 연결하는부분  , evaluation.questions = 질문데이터가 들어갈 DB테이블경로
                (question,),
            )
            question_id = cur.fetchone()[0]
    except Exception as exc:
        import traceback
        traceback.print_exc() # 어디서 예러가 났는지 정보 출력
        print(f"⚠ 질문 DB 저장 실패 → 대화기록에 남지 않습니다: {exc}")

    collected = collect_naver_related_articles(
        question_text=question,
        config=RELATED_NEWS_CONFIG,
        known_urls=known_urls,
        generator=generator,
    )
    # UUID 객체는 JSON 직렬화가 안 되므로 문자열로 변환
    collected["question_id"] = str(question_id) if question_id else None
    return collected
