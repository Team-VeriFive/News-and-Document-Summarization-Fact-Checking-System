"""검색 계층(search) 시험. 같은 가짜 DB·모델·bm25s·형태소 분석기로 노트북 검색 셀과 결과가 같은지 비교한다.

로컬에 bm25s·kiwipiepy가 없어 가짜 모듈을 쓴다. 실제 BM25 점수는 Colab에서 확인한다.
"""
import sys
import types
import unittest
from datetime import datetime, timezone
from types import SimpleNamespace
from unicodedata import normalize
from unittest import mock

import numpy as np

from tests import notebook
from tests.fakes import FakeDatabase, FakeEmbeddingModel
from verifive import interfaces
from verifive.db import _time
from verifive.search import HybridSearchManager, KeywordSearchManager, VectorSearchManager


class FakeBM25:
    """bm25s.BM25 대역. 점수 = 질문 단어가 문서에 나온 횟수 + 문서 위치에 따른 작은 차이(동점 방지)."""

    def __init__(self, method="lucene"):
        self.method = method

    def index(self, documents, show_progress=False):
        self.documents = documents

    def retrieve(self, queries, k, show_progress=False):
        terms = queries[0]
        scores = [sum(doc.count(t) for t in terms) - i * 0.001 for i, doc in enumerate(self.documents)]
        order = sorted(range(len(scores)), key=lambda i: -scores[i])[:k]
        return np.array([order]), np.array([[scores[i] for i in order]])


FAKE_BM25S = types.ModuleType("bm25s")
FAKE_BM25S.BM25 = FakeBM25


class FakeKiwi:
    """kiwipiepy.Kiwi 대역. 공백 단위로 자르고, 두 글자 이상이면 명사(NNG), 아니면 조사(JKS)로 표시."""

    def tokenize(self, text):
        return [SimpleNamespace(form=w, tag="NNG" if len(w) >= 2 else "JKS") for w in text.split()]


def chunk(cid, url, text, title="제목"):
    metadata = {"title": title, "url": url, "press": "언론", "published_at": "2026-12-01 09:00:00"}
    return {"chunk_id": cid, "article_id": url, "chunk_index": 0, "text": text, "token_count": len(text),
            "embedding_token_count": len(text) + 5, "metadata": metadata}


CHUNKS = [
    chunk("c1", "u1", "반도체 수출 증가 반도체"),
    chunk("c2", "u1", "날씨 맑음"),
    chunk("c3", "u2", "수출 정책 발표"),
    chunk("c4", "u3", "가 나 다"),
]


class FakeStore(interfaces.ArticleStore):
    def __init__(self, chunks):
        self.chunks = chunks
        self.load_calls = []

    def known_article_ids(self):
        return set()

    def add(self, vector_store, embeddings, articles):
        pass

    def load(self, article_ids=None):
        self.load_calls.append(article_ids)
        chunks = self.chunks if article_ids is None else [c for c in self.chunks if c["article_id"] in set(article_ids)]
        return {"chunks": chunks, "chunk_ids": [c["chunk_id"] for c in chunks]}


PUBLISHED = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
VECTOR_ROWS = [
    ("c1", "u1", 0, "반도체 수출 증가 반도체", 10, 15, "제목", "언론", PUBLISHED, 0.9),
    ("c3", "u2", 0, "수출 정책 발표", 8, 13, "제목", "언론", None, 0.5),
    ("c2", "u1", 1, "날씨 맑음", 5, 10, "제목", "언론", PUBLISHED, 0.1),
]


def notebook_namespace(db, store):
    """노트북 검색 셀 실행 환경. 전역 DATABASE·VectorLoadManager·ZoneInfo를 가짜로 채운다."""
    ns = {"np": np, "DATABASE": db, "ZoneInfo": lambda name: _time.KST, "normalize": normalize,
          "VectorLoadManager": lambda: store}
    with mock.patch.dict(sys.modules, {"bm25s": FAKE_BM25S}):
        return notebook.run_cells(ns, "# CELL 15.", "import bm25s", "class HybridSearchManager")


@unittest.skipUnless(notebook.available(), "원본 노트북 없음")
class VectorParityTest(unittest.TestCase):
    def run_both(self, **kwargs):
        mod_db, nb_db = FakeDatabase(results=[VECTOR_ROWS]), FakeDatabase(results=[VECTOR_ROWS])
        nb = notebook_namespace(nb_db, FakeStore(CHUNKS))
        mod = VectorSearchManager(FakeEmbeddingModel(), mod_db).search("반도체 수출", **kwargs)
        ref = nb["VectorSearchManager"](FakeEmbeddingModel()).search("반도체 수출", **kwargs)
        return mod, ref, mod_db, nb_db

    def test_same_results_and_sql(self):
        for kwargs in ({}, {"article_ids": ["u1", "u1"], "top_k": 2, "min_score": 0.3}):
            with self.subTest(kwargs=kwargs):
                mod, ref, mod_db, nb_db = self.run_both(**kwargs)
                self.assertEqual(mod, ref)
                (mod_sql, mod_params), (nb_sql, nb_params) = mod_db.cursor.executed[0], nb_db.cursor.executed[0]
                self.assertEqual(mod_sql, nb_sql)
                np.testing.assert_array_equal(mod_params[0], nb_params[0])
                self.assertEqual(mod_params[1:], nb_params[1:])

    def test_min_score_cuts_results(self):
        mod, _, _, _ = self.run_both(min_score=0.3)
        self.assertEqual([r["chunk_id"] for r in mod], ["c1", "c3"])
        self.assertIsNone(mod[1]["published_at"])
        self.assertEqual(mod[0]["published_at"], "2026-12-01 09:00:00")

    def test_empty_article_ids_skips_db(self):
        db = FakeDatabase()
        self.assertEqual(VectorSearchManager(FakeEmbeddingModel(), db).search("q", article_ids=[]), [])
        self.assertEqual(db.connect_count, 0)

    def test_invalid_input_raises(self):
        searcher = VectorSearchManager(FakeEmbeddingModel(), FakeDatabase())
        for kwargs in ({"query": " "}, {"query": "q", "top_k": 0}, {"query": "q", "top_k": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                searcher.search(**kwargs)


@unittest.skipUnless(notebook.available(), "원본 노트북 없음")
class KeywordAndHybridParityTest(unittest.TestCase):
    def setUp(self):
        self.store = FakeStore(CHUNKS)
        self.nb = notebook_namespace(FakeDatabase(), self.store)
        self.patch = mock.patch.dict(sys.modules, {"bm25s": FAKE_BM25S})
        self.patch.start()

    def tearDown(self):
        self.patch.stop()

    def test_keyword_same_as_notebook(self):
        mod = KeywordSearchManager(FakeKiwi(), self.store)
        ref = self.nb["KeywordSearchManager"](FakeKiwi())
        for query, ids, k in [("반도체 수출", None, 4), ("수출", ["u2"], 4), ("반도체 수출", None, 1),
                              ("가", None, 4), ("없는단어", None, 4)]:
            with self.subTest(query=query, ids=ids, k=k):
                self.assertEqual(mod.search(query, ids, k), ref.search(query, self.store.load(ids)["chunks"], ids, k))
        self.assertEqual(mod.search("반도체 수출")[0]["matched_terms"], ["반도체", "수출"])

    def test_hybrid_same_as_notebook(self):
        for kwargs in ({}, {"article_ids": ["u1"]}, {"top_k": 2, "vector_weight": 0.5, "keyword_weight": 0.5},
                       {"min_score": 0.95}):
            with self.subTest(kwargs=kwargs):
                mod_vector = VectorSearchManager(FakeEmbeddingModel(), FakeDatabase(results=[VECTOR_ROWS]))
                nb_vector = self.nb["VectorSearchManager"](FakeEmbeddingModel())
                self.nb["DATABASE"] = FakeDatabase(results=[VECTOR_ROWS])
                mod = HybridSearchManager(mod_vector, KeywordSearchManager(FakeKiwi(), self.store))
                ref = self.nb["HybridSearchManager"](nb_vector, self.nb["KeywordSearchManager"](FakeKiwi()))
                self.assertEqual(mod.search("반도체 수출", **kwargs), ref.search("반도체 수출", **kwargs))


class InterfaceTest(unittest.TestCase):
    def test_all_searchers_follow_interface(self):
        for cls in (VectorSearchManager, KeywordSearchManager, HybridSearchManager):
            self.assertTrue(issubclass(cls, interfaces.Searcher))

    def test_hybrid_uses_injected_searchers_only(self):
        vector, keyword = mock.Mock(), mock.Mock()
        vector.search.return_value = [{"chunk_id": "a", "score": 0.8}, {"chunk_id": "b", "score": 0.4}]
        keyword.search.return_value = [{"chunk_id": "b", "score": 3.0, "matched_terms": ["x"]}]
        result = HybridSearchManager(vector, keyword).search("q", article_ids=["u"], top_k=2, candidate_k=5)
        vector.search.assert_called_once_with("q", ["u"], 5, 0.3)
        keyword.search.assert_called_once_with("q", ["u"], 5)
        # a: 0.7*1.0 = 0.7, b: 0.7*0.0 + 0.3*1.0 = 0.3
        self.assertEqual([(h["chunk_id"], round(h["score"], 6), h["rank"]) for h in result], [("a", 0.7, 1), ("b", 0.3, 2)])
        self.assertEqual(result[1]["matched_terms"], ["x"])


if __name__ == "__main__":
    unittest.main()
