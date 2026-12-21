# 키워드 검색 구현 (BM25, Kiwi 형태소 분석기 사용)
import bm25s
from unicodedata import normalize


class KeywordSearchManager:
    def __init__(self, analyzer):
        self.__analyzer = analyzer

    def __terms(self, text):
        return [
            token.form.casefold()
            for token in self.__analyzer.tokenize(
                normalize("NFKC", text or "").casefold()
            )
            if token.tag.startswith(("N", "V", "M"))
            or token.tag in ("XR", "SL", "SH", "SN")
        ]

    def search(self, query, chunks, article_ids=None, top_k=4):
        if article_ids is not None:
            allowed = set(article_ids)
            chunks = [
                c for c in chunks if c.get("article_id") in allowed
            ]

        query_terms = self.__terms(query)

        if not chunks or not query_terms:
            return []

        documents = [self.__terms(c["text"]) for c in chunks]

        if not any(documents):
            return []

        index = bm25s.BM25(method="lucene")
        index.index(documents, show_progress=False)

        positions, scores = index.retrieve(
            [query_terms],
            k=min(top_k, len(chunks)),
            show_progress=False,
        )

        results = []

        for pos, score in zip(positions[0], scores[0]):
            if score <= 0:
                continue

            chunk = chunks[int(pos)]

            results.append({
                **(chunk.get("metadata") or {}),
                **chunk,
                "rank": len(results) + 1,
                "score": float(score),
                "matched_terms": sorted(
                    set(query_terms) & set(documents[int(pos)])
                ),
                "retrieval_group": "related",
                "source_type": "related",
            })
        # 변경: 결과를 모두 모은 뒤 반환합니다. (기존에는 for 문 안에 있어 첫 결과만 반환)
        return results
