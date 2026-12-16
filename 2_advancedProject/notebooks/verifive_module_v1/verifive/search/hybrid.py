"""HybridSearchManager — 벡터 검색과 키워드 검색 점수를 정규화해 가중 합산. 노트북 하이브리드 검색 셀.

점수 계산(의미)은 노트북과 같다:
  각 검색 결과의 점수를 검색기별로 min-max 정규화 → 가중치를 곱해 청크별로 합산 → 높은 순 top_k.
"""
from __future__ import annotations

from ..interfaces import Searcher


class HybridSearchManager(Searcher):
    """공개 인터페이스: search(query, article_ids=None, top_k=4, ...) -> 검색 결과 목록.

    vector_searcher: 벡터 검색기 (search(query, article_ids, top_k, min_score))
    keyword_searcher: 키워드 검색기 (search(query, article_ids, top_k))
    """

    def __init__(self, vector_searcher, keyword_searcher):
        self.__vector = vector_searcher
        self.__keyword = keyword_searcher

    def search(self, query, article_ids=None,
               top_k=4, candidate_k=8, min_score=0.3,
               vector_weight=0.7, keyword_weight=0.3):

        vector_hits = self.__vector.search(
            query, article_ids, candidate_k, min_score
        )

        keyword_hits = self.__keyword.search(
            query, article_ids, candidate_k
        )

        combined = {}

        for hits, weight in (
            (vector_hits, vector_weight),
            (keyword_hits, keyword_weight)
        ):
            if not hits:
                continue

            min_s = min(hit["score"] for hit in hits)
            max_s = max(hit["score"] for hit in hits)

            for hit in hits:
                entry = combined.setdefault(
                    hit["chunk_id"], {**hit, "score": 0.0}
                )

                normalized_score = (
                    (hit["score"] - min_s) / (max_s - min_s)
                    if max_s != min_s else 1.0
                )

                entry["score"] += weight * normalized_score

                if "matched_terms" in hit:
                    entry["matched_terms"] = hit["matched_terms"]

        ranked = sorted(
            combined.values(),
            key=lambda h: (-h["score"], h["chunk_id"])
        )

        return [
            {**hit, "rank": i}
            for i, hit in enumerate(ranked[:top_k], 1)
        ]
