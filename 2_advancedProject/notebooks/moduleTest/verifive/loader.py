from __future__ import annotations
from .common import faiss, np
from .connection import DATABASE, SERVICE_CONFIG_ID, SERVICE_MODEL_ID, ZoneInfo

# CELL 14. VectorLoadManager — PostgreSQL 저장 데이터 불러오기 (수동 호출용)
#
# - class VectorLoadManager
#   ➔ Drive 파일 복원 대신 Neon에서 필요한 벡터·청크·메타데이터를 조회합니다.
#   ➔ 외부에서 load()를 명시적으로 호출할 때만 동작합니다.
#   ➔ 파일 경로를 관리하던 __init__()은 제거합니다.
#
# - load(self, article_ids=None)
#   ➔ article_ids: 기사 URL 목록. None이면 현재 설정의 전체 데이터, 빈 목록이면 빈 저장소입니다.
#   ➔ 저장된 벡터를 재임베딩하지 않고 FAISS IndexFlatIP에 복원합니다.
#   ➔ 기존과 같은 index, chunks, embedding_model, chunk_ids를 반환합니다.
#   ➔ 서버 초기화·신규 저장·RAG 검색에서는 이 클래스를 호출하지 않습니다.

class VectorLoadManager:
    """공개 인터페이스: load(article_ids=None) -> vector_store."""

    def load(self, article_ids=None):
        sql = """
            SELECT c.chunk_id, a.url, c.chunk_index, c.chunk_text,
                   c.token_count, e.embedding_token_count, a.title, a.press, a.published_at, e.embedding
            FROM rag.embeddings e
            JOIN rag.chunks c ON c.chunk_id = e.chunk_id
            JOIN rag.articles a ON a.article_id = c.article_id
            WHERE c.config_id = %s AND e.model_id = %s
        """
        params = [SERVICE_CONFIG_ID, SERVICE_MODEL_ID]
        # 변경: 필요한 기사만 조회할 수 있습니다. 자동 전체 적재는 하지 않습니다.
        if article_ids is not None:
            sql += " AND a.url = ANY(%s)"
            params.append(list(article_ids))
        sql += " ORDER BY a.url, c.chunk_index"

        with DATABASE.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT model_name, dimension FROM rag.embedding_models WHERE model_id = %s", (SERVICE_MODEL_ID,))
            model_name, dimension = cur.fetchone()
            cur.execute(sql, params)
            rows = cur.fetchall()

        # DB 결과의 순서에 맞춰 인덱스와 청크를 구성합니다.
        index = faiss.IndexFlatIP(dimension)
        chunks, vectors = [], []
        for chunk_id, url, number, text, tokens, embedding_tokens, title, press, published_at, vector in rows:
            metadata = {"title": title, "url": url, "press": press,
                        "published_at": published_at.astimezone(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S") if published_at is not None else None}
            # 청크 ID는 DB UUID, 기사 필터용 article_id는 원본 호출 계약에 맞춰 URL을 사용합니다.
            chunks.append({"chunk_id": str(chunk_id), "article_id": url, "chunk_index": number,
                           "text": text, "token_count": tokens, "embedding_token_count": embedding_tokens,
                           "metadata": metadata})
            vectors.append(vector)
        if vectors:
            index.add(np.ascontiguousarray(vectors, dtype="float32"))

        return {"index": index, "chunks": chunks, "embedding_model": model_name,
                "chunk_ids": [c["chunk_id"] for c in chunks]}
