from __future__ import annotations
from .common import faiss, np
from .connection import DATABASE, SERVICE_CONFIG_ID, SERVICE_MODEL_ID, ZoneInfo

# CELL 15. VectorSearchManager — 질문과 의미가 유사한 기사 청크 검색
#
# - class VectorSearchManager
#   ➔ 질문 임베딩·L2 정규화·FAISS 검색·기사 필터링을 내부에서 처리합니다.
#   ➔ 외부에서는 search()를 호출해 검색 결과를 받습니다.
#
# - __init__(self, model)
#   ➔ 문서를 임베딩할 때 사용한 모델을 전달합니다.
#   ➔ __model: 질문을 벡터로 변환하는 모델입니다.
#
# - search(self, query, vector_store, article_ids=None, top_k=4, min_score=0.2)
#   ➔ query: 검색할 질문입니다.
#   ➔ vector_store: 검색 시점의 인덱스와 청크 목록입니다.
#   ➔ article_ids: 검색을 허용할 기사 ID 목록입니다.
#      None이면 전체 기사에서 검색하고, 빈 목록이면 빈 결과를 반환합니다.
#   ➔ top_k: 반환할 최대 청크 수입니다.
#   ➔ min_score: 검색 결과에 포함할 최소 내적 점수입니다.
#   ➔ 원본 청크와 메타데이터에 점수·구분을 추가한 목록을 반환합니다.
#   ➔ 기존 UI 검색 함수의 반환 형식을 유지합니다.
#
# 검색 흐름 요약
#   입력 검증 → 허용 기사 집합 만들기 → 빈 저장소/빈 허용목록이면 즉시 종료
#   → 질문 임베딩 + L2 정규화 → FAISS 검색 → 점수·기사 ID로 걸러 top_k개 반환
#
# ※ faiss는 앞 셀에서 import 되어 있다고 가정합니다.

class VectorSearchManager:
    """공개 인터페이스: search() -> 검색 결과 목록."""

    def __init__(self, model):
        # 모델을 내부에 보관하고 다른 셀의 전역 변수를 직접 읽지 않습니다.
        # (이름 앞의 __ 때문에 클래스 밖에서는 직접 접근하기 어려운 '비공개' 속성이 됩니다)
        self.__model = model

    def search(
        self,
        query,                # 검색할 질문 문자열
        vector_store,         # {"index": FAISS 인덱스, "chunks": 청크 목록} 형태의 저장소
        article_ids=None,     # 검색을 허용할 기사 ID (None=전체, 빈 목록=검색 안 함)
        top_k=4,              # 최대 반환 개수
        min_score=0.2,        # 이 점수 미만의 결과는 버림
    ):
        # 질문이 문자열이 아니거나 공백뿐이면 검색할 수 없으므로 오류
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query는 비어 있지 않은 문자열이어야 합니다.")

        # 임베딩 전 질문의 앞뒤 공백 제거
        query = query.strip()

        # top_k는 1 이상의 정수여야 한다. bool은 int의 하위 타입(True==1)이라 따로 걸러낸다.
        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
            raise ValueError("top_k는 1 이상의 정수여야 합니다.")

        # None은 전체 검색, 빈 목록은 검색할 기사가 없다는 의미입니다.
        # set으로 바꿔 두면 아래 반복문에서 포함 여부 확인(in)이 빠릅니다.
        allowed = None if article_ids is None else set(article_ids)
        # 저장소가 없거나(None) 허용 기사 목록이 비어 있으면 검색할 필요 없이 빈 결과
        if vector_store is None or allowed == set():
            return []

        # 호출자가 전달한 현재 메모리 저장소를 검색합니다. DB는 조회하지 않습니다.
        index = vector_store["index"]      # FAISS 인덱스(벡터 검색용)
        chunks = vector_store["chunks"]    # 인덱스 위치와 같은 순서의 원문 청크 목록

        # 인덱스가 없거나 벡터가 하나도 없으면 빈 결과
        if index is None or index.ntotal == 0:
            return []

        # 인덱스의 벡터 i번째 = 청크 목록의 i번째여야 한다. 개수가 다르면 저장소가 깨진 것이므로 오류
        if index.ntotal != len(chunks):
            raise ValueError("인덱스의 벡터 수와 청크 수가 일치하지 않습니다.")

        # 질문을 문서와 동일한 모델로 임베딩하고 float32로 변환합니다.
        # (FAISS는 float32 배열을 요구하며, 질문 1개이므로 형태는 (1, 차원))
        query_embedding = self.__model.encode(
            [query],
            convert_to_numpy=True,
            show_progress_bar=False,
        ).astype("float32")

        # 저장된 문서 벡터와 동일하게 L2 정규화를 적용합니다.
        # IndexFlatIP는 정규화된 벡터 간 내적을 계산하여 코사인 유사도를 구합니다.
        # (faiss.normalize_L2는 배열을 제자리(in-place)에서 정규화합니다)
        faiss.normalize_L2(query_embedding)

        # 변경: 기사 목록을 지정한 경우 검색 전에 대상 벡터 위치를 선별합니다.
        # 현재 수집분 전체를 검색하면 article_ids=None으로 호출하면 됩니다.
        if allowed is None:
            scores, indices = index.search(query_embedding, min(top_k, index.ntotal))
        else:
            selected = np.asarray([i for i, c in enumerate(chunks) if c.get("article_id") in allowed], dtype="int64")
            if not len(selected):
                return []
            # IndexFlatIP의 IDSelectorArray로 지정된 벡터만 내적 계산합니다.
            selector = faiss.IDSelectorArray(selected)
            params = faiss.SearchParameters(sel=selector)
            scores, indices = index.search(query_embedding, min(top_k, len(selected)), params=params)

        results = []
        # scores[0], indices[0]: 질문이 1개이므로 첫 행만 사용
        for score, chunk_idx in zip(scores[0], indices[0]):
            # FAISS는 후보를 채우지 못한 자리를 -1로 표시하므로 건너뜁니다.
            if chunk_idx < 0:
                continue

            # 내적 점수는 내림차순이므로 최소 점수 미만이면 중단합니다.
            # (이후 후보는 모두 더 낮은 점수라서 계속 볼 필요가 없음)
            if float(score) < min_score:
                break

            # 인덱스 위치와 같은 순서로 저장된 원문 청크를 가져옵니다.
            chunk = chunks[int(chunk_idx)]

            # 기존 UI와 RAG가 사용하는 반환 형식을 유지합니다.
            # 새 딕셔너리를 만들어 저장소의 원본 청크는 수정하지 않습니다.
            metadata = chunk.get("metadata") or {}   # 제목·언론사·날짜·URL 등 (없으면 빈 dict)
            results.append({
                **metadata,                          # 메타데이터를 먼저 펼치고
                **chunk,                             # 청크 필드를 덮어씀 (같은 키가 있으면 청크 값이 우선)
                "score": float(score),               # 이 질문과의 유사도 점수
                "retrieval_group": "related",        # 검색 그룹 표시 (관련 기사)
                "source_type": "related",            # 출처 유형 표시
            })

            # 필요한 개수를 채웠으면 종료
            if len(results) >= top_k:
                break

        return results

    def search_db(self, query, article_ids=None, top_k=4, min_score=0.2):
        """변경: DB 저장 데이터를 pgvector로 직접 검색합니다. FAISS와 독립된 검색입니다."""
        # 기존 search()의 입력 조건과 질문 임베딩 방식을 유지합니다.
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query는 비어 있지 않은 문자열이어야 합니다.")
        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
            raise ValueError("top_k는 1 이상의 정수여야 합니다.")
        allowed = None if article_ids is None else list(set(article_ids))
        if allowed == []:
            return []

        query_embedding = self.__model.encode([query.strip()], convert_to_numpy=True, show_progress_bar=False).astype("float32")
        faiss.normalize_L2(query_embedding)
        # pgvector의 <#>는 음의 내적입니다. 부호를 반전해 기존과 같은 점수를 사용합니다.
        # 변경: 해당 청킹·임베딩 설정과 대상 기사만 검색합니다.
        sql = """
            SELECT c.chunk_id, a.url, c.chunk_index, c.chunk_text, c.token_count,
                   e.embedding_token_count, a.title, a.press, a.published_at,
                   -(e.embedding <#> %s) AS score
            FROM rag.embeddings e
            JOIN rag.chunks c ON c.chunk_id = e.chunk_id
            JOIN rag.articles a ON a.article_id = c.article_id
            WHERE c.config_id = %s AND e.model_id = %s
        """
        params = [query_embedding[0], SERVICE_CONFIG_ID, SERVICE_MODEL_ID]
        if allowed is not None:
            sql += " AND a.url = ANY(%s)"
            params.append(allowed)
        # 정확 검색 기준: SQL에서 대상 청크를 내적 점수순으로 정렬하고 최대 K개만 반환합니다.
        sql += " ORDER BY score DESC, c.chunk_id LIMIT %s"
        params.append(top_k)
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
