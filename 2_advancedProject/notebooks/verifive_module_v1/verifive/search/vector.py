"""VectorSearchManager — 질문과 의미가 유사한 기사 청크를 pgvector로 검색. 노트북 CELL 15.

검색 흐름: 입력 검증 → 허용 기사 목록 → 빈 허용 목록이면 즉시 종료
          → 질문 임베딩 + L2 정규화 → pgvector 검색 → 최소 점수 기준을 적용해 top_k개 반환
"""
from __future__ import annotations

import numpy as np

from ..db import format_published_at
from ..interfaces import Searcher

# pgvector의 <#>는 음의 내적이다. 부호를 반전해 내적 점수(정규화 벡터끼리는 코사인 유사도)로 쓴다.
_SEARCH_SQL = """
    SELECT c.chunk_id, a.url, c.chunk_index, c.chunk_text, c.token_count,
           e.embedding_token_count, a.title, a.press, a.published_at,
           -(e.embedding <#> %s) AS score
    FROM news.embeddings e
    JOIN news.chunks c ON c.chunk_id = e.chunk_id
    JOIN news.articles a ON a.article_id = c.article_id
"""


class VectorSearchManager(Searcher):
    """공개 인터페이스: search(query, article_ids=None, top_k=4, min_score=0.2) -> 검색 결과 목록.

    model: 문서를 임베딩할 때 쓴 모델 (질문도 같은 모델로 임베딩)
    database: DatabaseConnectionManager
    """

    def __init__(self, model, database):
        self.__model = model
        self.__database = database

    def search(self, query, article_ids=None, top_k=4, min_score=0.2):
        """DB 저장 데이터를 pgvector로 직접 검색한다. article_ids가 None이면 전체, 빈 목록이면 빈 결과."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query는 비어 있지 않은 문자열이어야 합니다.")
        # top_k는 1 이상의 정수. bool은 int의 하위 타입(True==1)이라 따로 걸러낸다.
        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
            raise ValueError("top_k는 1 이상의 정수여야 합니다.")
        allowed = None if article_ids is None else list(set(article_ids))
        if allowed == []:
            return []

        query_embedding = self.__model.encode([query.strip()], convert_to_numpy=True, show_progress_bar=False).astype("float32")
        norm = np.linalg.norm(query_embedding)
        if norm:
            query_embedding /= norm

        sql = _SEARCH_SQL
        params = [query_embedding[0]]
        if allowed is not None:
            sql += " WHERE a.url = ANY(%s)"
            params.append(allowed)
        # 정확 검색: SQL에서 대상 청크를 내적 점수순으로 정렬하고 최대 top_k개만 받는다.
        sql += " ORDER BY score DESC, c.chunk_id LIMIT %s"
        params.append(top_k)
        with self.__database.connect() as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()

        results = []
        for chunk_id, url, number, text, tokens, embedding_tokens, title, press, published_at, score in rows:
            if score < min_score:
                break
            metadata = {"title": title, "url": url, "press": press,
                        "published_at": format_published_at(published_at)}
            results.append({**metadata, "chunk_id": str(chunk_id), "article_id": url,
                            "chunk_index": number, "text": text, "token_count": tokens,
                            "embedding_token_count": embedding_tokens, "metadata": metadata,
                            "score": float(score), "retrieval_group": "related", "source_type": "related"})
        return results
