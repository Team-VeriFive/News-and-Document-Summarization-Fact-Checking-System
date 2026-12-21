# CELL 14. VectorLoadManager — PostgreSQL 저장 데이터 불러오기
#
# - class VectorLoadManager
#   ➔ Neon에서 저장된 청크·메타데이터를 조회합니다.
#   ➔ 하이브리드 검색(HybridSearchManager)이 키워드 검색용 청크를 불러올 때 호출합니다.
#   ➔ 파일 경로를 관리하던 __init__()은 제거합니다.
#
# - load(self, article_ids=None, with_embedding=False)
#   ➔ article_ids: 기사 URL 목록. None이면 전체 데이터, 빈 목록이면 빈 결과입니다.
#   ➔ with_embedding: True면 news.embeddings도 JOIN해 embedding_token_count를 함께 가져옵니다.
#      False(기본)면 JOIN하지 않고, 청크에 embedding_token_count 키를 넣지 않습니다.
#   ➔ 키워드 검색에 필요한 청크를 조회하고 벡터 자체는 불러오지 않습니다.
#   ➔ {"chunks", "chunk_ids"}를 반환합니다. (변경: dimension, embedding_model 제외)

from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
from zoneinfo import ZoneInfo

from ..database import DATABASE

class VectorLoadManager:
    """공개 인터페이스: load(article_ids=None, with_embedding=False) -> {"chunks", "chunk_ids"}."""

    def load(self, article_ids=None, with_embedding=False):
        # 변경: 설정 조건 없이 모든 기사를 대상으로 합니다.
        # 변경: with_embedding일 때만 news.embeddings를 JOIN합니다. (embedding_token_count는 마지막 열)
        columns = "c.chunk_id, a.url, c.chunk_index, c.chunk_text, c.token_count, a.title, a.press, a.published_at"
        joins = "FROM news.chunks c JOIN news.articles a ON a.article_id = c.article_id"
        if with_embedding:
            columns += ", e.embedding_token_count"
            joins += " JOIN news.embeddings e ON e.chunk_id = c.chunk_id"
        sql = f"SELECT {columns} {joins}"
        params = []
        # 변경: 필요한 기사만 조회할 수 있습니다. 자동 전체 적재는 하지 않습니다.
        if article_ids is not None:
            sql += " WHERE a.url = ANY(%s)"
            params.append(list(article_ids))
        sql += " ORDER BY a.url, c.chunk_index"

        with DATABASE.connect() as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()

        # DB 결과의 순서에 맞춰 청크를 구성합니다.
        chunks = []
        # 변경: 열 순서가 바뀌었습니다. embedding_token_count는 with_embedding일 때만 마지막 열로 옵니다.
        for row in rows:
            chunk_id, url, number, text, tokens, title, press, published_at = row[:8]
            metadata = {"title": title, "url": url, "press": press,
                        "published_at": published_at.astimezone(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S") if published_at is not None else None}
            # 청크 ID는 DB UUID, 기사 필터용 article_id는 원본 호출 계약에 맞춰 URL을 사용합니다.
            chunk = {"chunk_id": str(chunk_id), "article_id": url, "chunk_index": number,
                     "text": text, "token_count": tokens, "metadata": metadata}
            if with_embedding:
                chunk["embedding_token_count"] = row[8]
            chunks.append(chunk)

        return {"chunks": chunks, "chunk_ids": [c["chunk_id"] for c in chunks]}
