# 하이브리드검색 구현 (벡터 검색 + 키워드 검색 점수 결합)
from ..storage import VectorLoadManager


class HybridSearchManager:
    def __init__(self, vector_searcher, keyword_searcher):
        self._vector = vector_searcher
        self._keyword = keyword_searcher

    # 변경: 벡터·키워드 검색 대상 기사를 따로 받습니다. (None이면 전체)
    def search(self, query, vector_article_ids=None, keyword_article_ids=None,
           top_k=4, candidate_k=8, min_score=0.3,
           vector_weight=0.7, keyword_weight=0.3):

        vector_hits = self._vector.search(
            query, vector_article_ids, candidate_k, min_score
        )

        keyword_hits = self._keyword.search(
            query, VectorLoadManager().load(keyword_article_ids)["chunks"], keyword_article_ids, candidate_k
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
