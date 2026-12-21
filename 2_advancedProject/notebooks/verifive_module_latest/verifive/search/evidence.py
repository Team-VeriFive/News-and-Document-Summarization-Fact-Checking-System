# 기사·브리핑 검색 결과 합치기 — EvidenceSearchManager
#
# - class EvidenceSearchManager
#   ➔ 기사 하이브리드 검색과 브리핑 벡터 검색을 한 뒤 두 결과를 합칩니다.
#   ➔ 외부에서는 search()를 호출해 답변 근거 목록을 받습니다.
#
# - __init__(self, model)
#   ➔ 문서를 임베딩할 때 사용한 모델을 전달합니다.
#   ➔ 이 모델로 VectorSearchManager를, Kiwi 형태소 분석기로 KeywordSearchManager를 만들고
#      둘을 묶은 HybridSearchManager를 내부에 만듭니다.
#
# - search(self, query, keyword_article_ids)
#   ➔ keyword_article_ids: 키워드 검색 대상 기사 ID(= URL) 목록입니다. (이번 질문의 수집 기사)
#      벡터 검색은 DB 전체에서 합니다.
#   ➔ 기사 검색(related_top_k, related_min_score)과 브리핑 검색(briefing_top_k, briefing_min_score)을 합니다.
#   ➔ 합친 결과의 청크 ID로 DB에서 임베딩을 가져와 질문과의 점수를 다시 계산합니다.
#   ➔ 종류별 상위 min_k_per_source개를 먼저 넣고, 남은 자리는 점수순으로 채워
#      total_top_k개를 점수 높은 순으로 반환합니다.
#   ➔ 반환 형식은 VectorSearchManager.search()와 같습니다. (score는 다시 계산한 점수)
#
# ※ ASK_CONFIG는 노트북에서는 UI 셀(cell 23)에 있지만, 모듈에서는 이 파일에 두고 service/server.py가 import해서 씁니다.
#   (search가 service를 import하면 순환 import가 되기 때문) search()를 호출할 때 읽습니다.

import numpy as np
from kiwipiepy import Kiwi   # 키워드 검색용 형태소 분석기

from ..database import DATABASE
from .hybrid import HybridSearchManager
from .keyword import KeywordSearchManager
from .vector import VectorSearchManager

# 변경: 브리핑 검색 개수·기준 점수와 기사·브리핑 합치기 설정 추가
ASK_CONFIG = {"related_top_k": 4, "related_min_score": 0.2,     # CELL 16와 같은 값
              "briefing_top_k": 4, "briefing_min_score": 0.2,   # 브리핑 검색
              "total_top_k": 4, "min_k_per_source": 1}          # 합친 최종 개수 / 종류별 최소 포함 수


class EvidenceSearchManager:
    """공개 인터페이스: search(query, keyword_article_ids) -> 검색 결과 목록."""

    def __init__(self, model):
        self.__model = model
        self.__vector = VectorSearchManager(model)
        # 추가: 기사 하이브리드 검색 (키워드 검색은 Kiwi 형태소 분석기 사용)
        self.__hybrid = HybridSearchManager(self.__vector, KeywordSearchManager(Kiwi()))

    def search(self, query, keyword_article_ids):
        # 1) 기사·브리핑을 각각 검색합니다.
        # 변경: 기사는 하이브리드 검색. 키워드는 수집 기사, 벡터는 DB 전체(vector_article_ids=None)입니다.
        article_hits = self.__hybrid.search(
            query, vector_article_ids=None, keyword_article_ids=keyword_article_ids,
            top_k=ASK_CONFIG["related_top_k"], min_score=ASK_CONFIG["related_min_score"])
        briefing_hits = self.__vector.search_briefings(
            query, top_k=ASK_CONFIG["briefing_top_k"], min_score=ASK_CONFIG["briefing_min_score"])
        if not article_hits and not briefing_hits:
            return []

        # 2) 질문 임베딩 (검색과 같은 방식)
        query_embedding = self.__model.encode([query.strip()], convert_to_numpy=True, show_progress_bar=False).astype("float32")[0]
        norm = np.linalg.norm(query_embedding)
        if norm:
            query_embedding /= norm

        # 3) 청크 ID로 DB에서 임베딩을 가져옵니다.
        embeddings = {}
        with DATABASE.connect() as conn, conn.cursor() as cur:
            for table, hits in (("news.embeddings", article_hits), ("press_briefings.embeddings", briefing_hits)):
                if not hits:
                    continue
                cur.execute(f"SELECT chunk_id, embedding::real[] FROM {table} WHERE chunk_id = ANY(%s::uuid[])",
                            ([hit["chunk_id"] for hit in hits],))
                for chunk_id, embedding in cur.fetchall():
                    embeddings[str(chunk_id)] = np.asarray(embedding, dtype="float32")

        # 4) 질문과의 점수를 다시 계산하고 점수 높은 순으로 정렬합니다.
        def rescore(hits):
            scored = [{**hit, "score": float(np.dot(query_embedding, embeddings[hit["chunk_id"]]))} for hit in hits]
            return sorted(scored, key=lambda hit: -hit["score"])

        article_hits, briefing_hits = rescore(article_hits), rescore(briefing_hits)

        # 5) 종류별 상위 min_k_per_source개를 먼저 넣고, 남은 자리는 점수순으로 채웁니다.
        total_k, min_k = ASK_CONFIG["total_top_k"], ASK_CONFIG["min_k_per_source"]
        selected = article_hits[:min_k] + briefing_hits[:min_k]
        rest = sorted(article_hits[min_k:] + briefing_hits[min_k:], key=lambda hit: -hit["score"])
        selected += rest[:max(0, total_k - len(selected))]
        return sorted(selected, key=lambda hit: -hit["score"])[:total_k]
