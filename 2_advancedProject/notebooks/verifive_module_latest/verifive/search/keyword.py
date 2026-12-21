# 키워드 검색 구현 (BM25, Kiwi 형태소 분석기 사용)
import bm25s
from unicodedata import normalize


class KeywordSearchManager:
    def __init__(self, analyzer):  # Kiwi 같은 한국어 형태소 분석기
        self.__analyzer = analyzer

    def __terms(self, text): # 텍스트를 검색용 단어 목록으로 변환
        return [
            token.form.casefold() # 소문자로 통일
            for token in self.__analyzer.tokenize(
                normalize("NFKC", text or "").casefold()  # NFKC 정규화: 전각/반각, 호환 문자 등을 표준 형태로 통일
            )
            if token.tag.startswith(("N", "V", "M"))
            or token.tag in ("XR", "SL", "SH", "SN")
        ]

    def search(self, query, chunks, article_ids=None, top_k=4):
        if article_ids is not None:
            allowed = set(article_ids)  # set을 써서 조회속도 향상
            chunks = [
                c for c in chunks if c.get("article_id") in allowed
            ]

        query_terms = self.__terms(query)

        if not chunks or not query_terms:  # 청크나 쿼리 단어가 없으면 빈 리스트를 반환
            return []

        documents = [self.__terms(c["text"]) for c in chunks]

        if not any(documents):
            return []

        index = bm25s.BM25(method="lucene")  # BM25 라이브러리
        index.index(documents, show_progress=False)

        positions, scores = index.retrieve(
            [query_terms],
            k=min(top_k, len(chunks)),
            show_progress=False,
        )

        results = [] # 키워드 검색 결과 값을 담는 리스트

        for pos, score in zip(positions[0], scores[0]): # 점수 0 이하는 제외
            if score <= 0:
                continue

            chunk = chunks[int(pos)]

            results.append({
                **(chunk.get("metadata") or {}),
                **chunk,
                "rank": len(results) + 1,
                "score": float(score),
                "matched_terms": sorted(                                                    # 쿼리와 문서가 실제로 겹친 단어(교집합)
                    set(query_terms) & set(documents[int(pos)])
                ),
                "retrieval_group": "related",
                "source_type": "related",
            })
        # 변경: 결과를 모두 모은 뒤 반환합니다. (기존에는 for 문 안에 있어 첫 결과만 반환)
        return results
