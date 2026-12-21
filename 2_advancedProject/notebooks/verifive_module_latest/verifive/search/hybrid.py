# 하이브리드검색 구현 (벡터 검색 + 키워드 검색 점수 결합)
from ..storage import VectorLoadManager


class HybridSearchManager:
    def __init__(self, vector_searcher, keyword_searcher):
        self._vector = vector_searcher    # 벡터 검색기 객체를 인스턴스 속성에 저장   ,  인스턴스 속성(쉽게말하면 객체 자기자신을지정한다)
        self._keyword = keyword_searcher  # 키워드 검색기 객체를 인스턴스 속성에 저장

    # 변경: 벡터·키워드 검색 대상 기사를 따로 받습니다. (None이면 전체)
    def search(self, query, vector_article_ids=None, keyword_article_ids=None,
           top_k=4, candidate_k=8, min_score=0.3,       
           vector_weight=0.7, keyword_weight=0.3):  # 가중치 지정 

        vector_hits = self._vector.search(                                      #  vector_hit : 벡터 검색기의 query, article_ids, candidate_k, min_score 가져온다
            query, vector_article_ids, candidate_k, min_score
        )

        keyword_hits = self._keyword.search(                                    # keyword_hits : 키워드 검색기의  query, VectorLoadManager 에서 (article_ids,chunks), candidate_k 를 가져온다
            query, VectorLoadManager().load(keyword_article_ids)["chunks"], keyword_article_ids, candidate_k
        )

        combined = {} # 하이브리드 최종검색(결과)을 담는 딕셔너리

      
        for hits, weight in (                   # 여기서 weight : 위에서 지정한 가중치
            (vector_hits, vector_weight),
            (keyword_hits, keyword_weight)
        ):
            if not hits:
                continue

            min_s = min(hit["score"] for hit in hits)   # 최소값
            max_s = max(hit["score"] for hit in hits)   # 최대값

            for hit in hits:
                entry = combined.setdefault(
                    hit["chunk_id"], {**hit, "score": 0.0}
                )

                normalized_score = (                                 # 점수 계산 
                    (hit["score"] - min_s) / (max_s - min_s)
                    if max_s != min_s else 1.0               # 최대값이랑 최소값이 같으면 1.0을 반환해라
                )

                entry["score"] += weight * normalized_score  # 최종 점수

                if "matched_terms" in hit:
                    entry["matched_terms"] = hit["matched_terms"]

        ranked = sorted(
            combined.values(),          # chunk_id별로 점수를 합산해 둔 딕셔너리(청크 정보 + 최종점수)
            key=lambda h: (-h["score"], h["chunk_id"]) # key가 알려주는 기준대로 정렬한 새 리스트를 만들기 , lambda h : 각 항목에 h(정수,청크id) 에대해 튜플 기준값
        )

        return [
            {**hit, "rank": i}   # 기존 딕셔너리 hit의 모든 키를 복사하고 "rank"를 추가한 새 딕셔너리를 만든다 (hit 원본은 수정하지않음)
            for i, hit in enumerate(ranked[:top_k], 1) # 정렬된 리스트에서 top_k개 만큼 다른다 , enumerate : 1부터 시작(기존값0부터)
        ]
