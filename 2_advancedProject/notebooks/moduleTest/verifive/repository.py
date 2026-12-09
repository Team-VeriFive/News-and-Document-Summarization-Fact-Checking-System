from __future__ import annotations
from .connection import DATABASE, SERVICE_CONFIG_ID, SERVICE_MODEL_ID
from .store import VectorStoreManager

# ───────────── 1) 벡터 저장소 (CELL 13·14 래퍼) ─────────────
class VectorRepository:
    """DB 저장·기사 URL 조회를 연결하고 현재 수집분 vector_store만 메모리에 보관합니다.

    - 변경: 초기화 시 기존 벡터를 복원하지 않습니다.
    - add()는 이번에 생성한 청크·임베딩·정제 기사를 저장합니다.
    - 기존 누적 인덱스와 병합하지 않고 현재 수집분으로 store를 교체합니다.
    """

    def __init__(self):
        self._manager = VectorStoreManager()  # 변경: Drive 경로 인자 제거
        self.store = None                     # 변경: 기존 DB 벡터를 불러오지 않음

    def known_article_ids(self):
        """현재 설정으로 저장 완료된 기사 URL 집합. 기존 수집부의 URL 비교 방식 유지."""
        # 변경: 메모리 청크 대신 DB에서 URL만 조회합니다. 벡터는 읽지 않습니다.
        with DATABASE.connect() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT a.url
                FROM rag.articles a
                JOIN rag.chunks c ON c.article_id = a.article_id
                LEFT JOIN rag.embeddings e ON e.chunk_id = c.chunk_id AND e.model_id = %s
                WHERE c.config_id = %s
                GROUP BY a.url
                HAVING COUNT(*) = COUNT(e.embedding_id)
            """, (SERVICE_MODEL_ID, SERVICE_CONFIG_ID))
            return {row[0] for row in cur.fetchall()}

    def add(self, new_store, embeddings, articles):
        # 변경: 정제 기사 객체를 전달하여 pgvector 형식으로 저장합니다.
        self._manager.save(new_store, embeddings, articles)
        # 현재 수집분만 보관합니다. DB 저장본 재조회·병합은 하지 않습니다.
        self.store = new_store

