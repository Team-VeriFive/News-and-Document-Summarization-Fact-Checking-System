"""KeywordSearchManager — 형태소 단위 BM25 키워드 검색. 노트북 키워드 검색 셀.

노트북은 search(query, chunks, article_ids, top_k)로 청크를 직접 받았다.
여기서는 Searcher 인터페이스에 맞춰 search(query, article_ids, top_k)로 받고, 청크는 저장소에서 읽는다.
"""
from __future__ import annotations

from unicodedata import normalize

from ..interfaces import Searcher


class KeywordSearchManager(Searcher):
    """공개 인터페이스: search(query, article_ids=None, top_k=4) -> 검색 결과 목록.

    analyzer: 형태소 분석기 (kiwipiepy.Kiwi 형태, tokenize() 사용)
    store: ArticleStore (load(article_ids)로 검색 대상 청크를 읽음)
    """

    def __init__(self, analyzer, store):
        self.__analyzer = analyzer
        self.__store = store

    def __terms(self, text):
        # 명사(N)·동사/형용사(V)·부사(M) 계열과 어근·외국어·한자·숫자만 검색어로 쓴다
        return [
            token.form.casefold()
            for token in self.__analyzer.tokenize(
                normalize("NFKC", text or "").casefold()
            )
            if token.tag.startswith(("N", "V", "M"))
            or token.tag in ("XR", "SL", "SH", "SN")
        ]

    def search(self, query, article_ids=None, top_k=4):
        import bm25s   # 검색할 때만 불러온다

        chunks = self.__store.load(article_ids)["chunks"]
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

        return results
