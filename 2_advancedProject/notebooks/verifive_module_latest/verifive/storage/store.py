# CELL 13. VectorStoreManager — PostgreSQL 누적 저장
#
# *** 의존성 ***
# DATABASE, CHUNK_CONFIG_ID, EMBEDDING_MODEL_ID (CELL 2)
# CHUNK_CONFIG (CELL 11), EMBEDDING_CONFIG (CELL 12)
#
# - class VectorStoreManager
#   ➔ 기존 Drive 파일 저장을 Neon의 기사·청크·임베딩 테이블 저장으로 변경합니다.
#   ➔ 외부에서는 save()를 호출하고, SQL 저장 과정은 내부에서 처리합니다.
#   ➔ 파일 경로를 관리하던 __init__()은 필요하지 않아 제거합니다.
#
# - save(self, vector_store, embeddings, articles)
#   ➔ vector_store: CELL 12에서 생성한 신규 청크와 임베딩 차원 정보입니다.
#   ➔ embeddings: 같은 청크 순서의 정규화된 float32 배열입니다.
#   ➔ articles: 정제 본문(Article.body)을 저장하기 위해 추가로 받습니다.
#   ➔ 기존 데이터는 유지하고, 현재 설정으로 저장 완료된 기사는 건너뜁니다.
#   ➔ 설정 ID는 check_config_ids()(CELL 12)가 채운 CHUNK_CONFIG_ID / EMBEDDING_MODEL_ID를 씁니다.
#     비어 있으면 오류를 냅니다. 설정 검사·등록은 save()에서 하지 않습니다.
#   ➔ PostgreSQL이 생성한 기사·청크 ID를 FK 연결에 사용합니다.
#   ➔ 기존 벡터 전체 불러오기, 인덱스 병합 및 누적 저장소 반환은 제거합니다.
#
# 저장 흐름: 신규 기사 → 청크 → 임베딩 저장(한 트랜잭션).
# 정제 전 본문(raw_body)은 DB에 저장하지 않습니다.

from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
from datetime import datetime
from zoneinfo import ZoneInfo

from ..database import DATABASE
from ..embedding import embedder

class VectorStoreManager:
    """공개 인터페이스: save(vector_store, embeddings, articles)."""

    def save(self, vector_store, embeddings, articles):
        # 기존과 동일하게 청크·벡터 순서와 크기를 확인합니다.
        chunks = vector_store["chunks"]
        if embeddings.shape != (len(chunks), vector_store["dimension"]):
            raise ValueError("청크 수·벡터 수·차원이 일치해야 합니다.")

        # 변경: 기사 전체 정제 본문을 저장할 수 있도록 URL로 기사 객체를 연결합니다.
        article_map = {art.url: art for art in articles}
        grouped = {}
        for chunk, vector in zip(chunks, embeddings):
            grouped.setdefault(chunk["article_id"], []).append((chunk, vector))

        # 변경: 파일 읽기·병합·재작성 대신 DB에 신규 데이터만 저장합니다.
        config_id, model_id = embedder.CHUNK_CONFIG_ID, embedder.EMBEDDING_MODEL_ID
        # 변경: 설정 검사·등록은 check_config_ids() / add_configs()로 옮겼습니다.
        if config_id is None or model_id is None:
            raise ValueError("설정 ID가 없습니다. check_config_ids()를 먼저 실행해야 합니다.")
        with DATABASE.connect() as conn, conn.cursor() as cur:
            for url, group in grouped.items():
                art = article_map[url]
                # 변경: 네이버의 시간대 없는 발행 시각은 KST로 해석합니다.
                # None은 None으로 전달합니다. PostgreSQL timestamptz가 시점을 보존합니다.
                published_at = datetime.fromisoformat(art.published_at) if art.published_at else None
                if published_at is not None and published_at.tzinfo is None:
                    published_at = published_at.replace(tzinfo=ZoneInfo("Asia/Seoul"))

                # 동일 URL은 덮어쓰지 않습니다. 정제 본문만 저장합니다.
                cur.execute("""
                    INSERT INTO news.articles (url, title, press, published_at, cleaned_text)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (url) DO NOTHING
                """, (url, art.title, art.press, published_at, art.body))
                cur.execute("SELECT article_id, cleaned_text FROM news.articles WHERE url = %s", (url,))
                article_id, saved_body = cur.fetchone()

                # 변경: 현재 청킹·임베딩 설정의 저장 완료 여부만 확인합니다.
                # 기존 임베딩 자체는 조회하지 않습니다.
                cur.execute("""
                    SELECT COUNT(*), COUNT(e.embedding_id)
                    FROM news.chunks c
                    LEFT JOIN news.embeddings e ON e.chunk_id = c.chunk_id AND e.model_id = %s
                    WHERE c.article_id = %s AND c.config_id = %s
                """, (model_id, article_id, config_id))
                total, embedded = cur.fetchone()
                if total and total == embedded:
                    continue
                # 같은 URL의 기존 정제 본문과 다른 내용으로 청크를 연결하면 안 됩니다.
                # 중복 기사 덮어쓰기 정책은 추가하지 않습니다.
                if saved_body != art.body:
                    raise ValueError(f"기존 정제 본문과 일치하지 않습니다: {url}")

                embedding_rows = []
                for chunk, vector in group:
                    # DB가 생성한 청크 ID를 사용합니다. 기존 조합은 재사용합니다.
                    cur.execute("""
                        INSERT INTO news.chunks (article_id, config_id, chunk_index, chunk_text, token_count)
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (article_id, config_id, chunk_index) DO NOTHING
                    """, (article_id, config_id, chunk["chunk_index"], chunk["text"], chunk["token_count"]))
                    cur.execute("""
                        SELECT chunk_id, chunk_text, token_count FROM news.chunks
                        WHERE article_id = %s AND config_id = %s AND chunk_index = %s
                    """, (article_id, config_id, chunk["chunk_index"]))
                    chunk_id, saved_text, saved_tokens = cur.fetchone()
                    if (saved_text, saved_tokens) != (chunk["text"], chunk["token_count"]):
                        raise ValueError(f"기존 청크와 일치하지 않습니다: {url}")
                    # pgvector 어댑터를 통해 원래 임베딩 배열을 저장합니다. 재임베딩하지 않습니다.
                    embedding_rows.append((chunk_id, model_id, len(vector), vector, chunk["embedding_token_count"]))

                cur.executemany("""
                    INSERT INTO news.embeddings (chunk_id, model_id, dimension, embedding, embedding_token_count)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (chunk_id, model_id) DO NOTHING
                """, embedding_rows)
        # 변경: DB 저장만 담당하므로 누적 vector_store를 반환하지 않습니다.
