# CELL 15. VectorSearchManager — 질문과 의미가 유사한 기사 청크 검색
#
# - class VectorSearchManager
#   ➔ 질문 임베딩·L2 정규화·pgvector 검색·기사 필터링을 내부에서 처리합니다.
#   ➔ 외부에서는 search()를 호출해 검색 결과를 받습니다.
#
# - __init__(self, model)
#   ➔ 문서를 임베딩할 때 사용한 모델을 전달합니다.
#   ➔ __model: 질문을 벡터로 변환하는 모델입니다.
#
# - search(self, query, article_ids=None, top_k=4, min_score=0.2)
#   ➔ query: 검색할 질문입니다.
#   ➔ 현재 설정에 해당하는 DB 저장 청크를 검색합니다.
#   ➔ article_ids: 검색을 허용할 기사 ID 목록입니다.
#      None이면 전체 기사에서 검색하고, 빈 목록이면 빈 결과를 반환합니다.
#   ➔ top_k: 반환할 최대 청크 수입니다.
#   ➔ min_score: 검색 결과에 포함할 최소 내적 점수입니다.
#   ➔ 원본 청크와 메타데이터에 점수·구분을 추가한 목록을 반환합니다.
#   ➔ 기존 UI 검색 함수의 반환 형식을 유지합니다.
#
# 검색 흐름 요약
#   입력 검증 → 허용 기사 집합 만들기 → 빈 허용목록이면 즉시 종료
#   → 질문 임베딩 + L2 정규화 → pgvector 검색 → 유사도 기준을 적용해 top_k개 반환
#

from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
from zoneinfo import ZoneInfo

import numpy as np

from ..database import DATABASE

class VectorSearchManager:
    """공개 인터페이스: search() -> 검색 결과 목록."""

    def __init__(self, model):
        # 모델을 내부에 보관하고 다른 셀의 전역 변수를 직접 읽지 않습니다.
        # (이름 앞의 __ 때문에 클래스 밖에서는 직접 접근하기 어려운 '비공개' 속성이 됩니다)
        self.__model = model

    def search(self, query, article_ids=None, top_k=4, min_score=0.2):
        """DB 저장 데이터를 pgvector로 직접 검색합니다."""
        # 기존 검색의 입력 조건과 질문 임베딩 방식을 유지합니다.
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query는 비어 있지 않은 문자열이어야 합니다.")
        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
            raise ValueError("top_k는 1 이상의 정수여야 합니다.")
        allowed = None if article_ids is None else list(set(article_ids))
        if allowed == []:
            return []

        query_embedding = self.__model.encode([query.strip()], convert_to_numpy=True, show_progress_bar=False).astype("float32")
        norm = np.linalg.norm(query_embedding)
        if norm:
            query_embedding /= norm
        # pgvector의 <#>는 음의 내적입니다. 부호를 반전해 기존과 같은 점수를 사용합니다.
        # 변경: 해당 청킹·임베딩 설정과 대상 기사만 검색합니다.
        # 변경: 설정 조건 없이 대상 기사만 검색합니다. (기존) WHERE c.config_id = %s AND e.model_id = %s
        sql = """
            SELECT c.chunk_id, a.url, c.chunk_index, c.chunk_text, c.token_count,
                   e.embedding_token_count, a.title, a.press, a.published_at,
                   -(e.embedding <#> %s) AS score
            FROM news.embeddings e
            JOIN news.chunks c ON c.chunk_id = e.chunk_id
            JOIN news.articles a ON a.article_id = c.article_id
        """
        params = [query_embedding[0]]
        if allowed is not None:
            sql += " WHERE a.url = ANY(%s)"
            params.append(allowed)
        # 정확 검색 기준: SQL에서 대상 청크를 내적 점수순으로 정렬하고 최대 K개만 반환합니다.
        sql += " ORDER BY score DESC, c.chunk_id LIMIT %s"
        params.append(top_k)
        # 추가: article_ids가 없으면 HNSW 인덱스를 타는 쿼리로 검색합니다. (있으면 위의 기존 정확 검색 그대로)
        #   인덱스(news_embeddings_hnsw_ip)와 같은 식(embedding::vector(1024) <#> 질문)으로 정렬해야 인덱스를 탑니다.
        #   인덱스로 상위 K개 청크를 먼저 고른 뒤 조인합니다. 반환 열·점수·정렬은 기존과 같습니다.
        if allowed is None:
            sql = """
                WITH nearest AS MATERIALIZED (
                    SELECT e.chunk_id, e.embedding_token_count,
                           -(e.embedding::vector(1024) <#> %s) AS score
                    FROM news.embeddings e
                    ORDER BY e.embedding::vector(1024) <#> %s
                    LIMIT %s
                )
                SELECT c.chunk_id, a.url, c.chunk_index, c.chunk_text, c.token_count,
                       n.embedding_token_count, a.title, a.press, a.published_at, n.score
                FROM nearest n
                JOIN news.chunks c ON c.chunk_id = n.chunk_id
                JOIN news.articles a ON a.article_id = c.article_id
                ORDER BY n.score DESC, c.chunk_id
            """
            params = [query_embedding[0], query_embedding[0], top_k]
        with DATABASE.connect() as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()

        results = []
        for chunk_id, url, number, text, tokens, embedding_tokens, title, press, published_at, score in rows:
            if score < min_score:
                break
            # 변경: DB에서 조회한 시점을 KST 문자열로 변환. 기존 RAG 형식은 유지합니다.
            metadata = {"title": title, "url": url, "press": press,
                        "published_at": published_at.astimezone(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S") if published_at is not None else None}
            results.append({**metadata, "chunk_id": str(chunk_id), "article_id": url,
                            "chunk_index": number, "text": text, "token_count": tokens,
                            "embedding_token_count": embedding_tokens, "metadata": metadata,
                            "score": float(score), "retrieval_group": "related", "source_type": "related"})
        return results

    def search_briefings(self, query, top_k=4, min_score=0.2):
        """추가: 정부 브리핑 청크를 pgvector로 검색합니다. search()와 같은 방식이며 테이블만 press_briefings입니다."""
        # search()와 같은 입력 조건과 질문 임베딩 방식을 사용합니다.
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query는 비어 있지 않은 문자열이어야 합니다.")
        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
            raise ValueError("top_k는 1 이상의 정수여야 합니다.")

        query_embedding = self.__model.encode([query.strip()], convert_to_numpy=True, show_progress_bar=False).astype("float32")
        norm = np.linalg.norm(query_embedding)
        if norm:
            query_embedding /= norm
        # 브리핑은 질문별 수집이 없으므로 전체 브리핑에서 검색합니다.
        # 변경: HNSW 인덱스(press_briefings_embeddings_hnsw_ip)를 타는 쿼리로 검색합니다.
        #   인덱스와 같은 식(embedding::vector(1024) <#> 질문)으로 정렬해야 인덱스를 탑니다.
        #   인덱스로 상위 K개 청크를 먼저 고른 뒤 조인합니다. 반환 열·점수·정렬은 기존과 같습니다.
        sql = """
            WITH nearest AS MATERIALIZED (
                SELECT e.chunk_id, e.embedding_token_count,
                       -(e.embedding::vector(1024) <#> %s) AS score
                FROM press_briefings.embeddings e
                ORDER BY e.embedding::vector(1024) <#> %s
                LIMIT %s
            )
            SELECT c.chunk_id, t.url, c.chunk_index, c.chunk_text, c.token_count,
                   n.embedding_token_count, t.title, t.press, t.published_at, n.score
            FROM nearest n
            JOIN press_briefings.chunks c ON c.chunk_id = n.chunk_id
            JOIN press_briefings.transcripts t ON t.transcript_id = c.transcript_id
            ORDER BY n.score DESC, c.chunk_id
        """
        with DATABASE.connect() as conn, conn.cursor() as cur:
            cur.execute(sql, [query_embedding[0], query_embedding[0], top_k])   # 변경: 질문 벡터를 점수·정렬에 두 번 사용
            rows = cur.fetchall()

        # 결과 형식은 search()와 같습니다. (article_id 자리에는 브리핑 URL)
        results = []
        for chunk_id, url, number, text, tokens, embedding_tokens, title, press, published_at, score in rows:
            if score < min_score:
                break
            metadata = {"title": title, "url": url, "press": press,
                        "published_at": published_at.astimezone(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S") if published_at is not None else None}
            results.append({**metadata, "chunk_id": str(chunk_id), "article_id": url,
                            "chunk_index": number, "text": text, "token_count": tokens,
                            "embedding_token_count": embedding_tokens, "metadata": metadata,
                            "score": float(score), "retrieval_group": "related", "source_type": "related"})
        return results
