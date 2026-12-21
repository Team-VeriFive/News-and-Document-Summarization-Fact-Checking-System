from __future__ import annotations

import copy
import unittest

from reranking.reranker import CrossEncoderReranker, SearchDBReranker


class FakeCrossEncoder:
    def __init__(self, scores):
        self.scores = scores
        self.calls = []
        self.device = "cpu"
        self.config = type("Config", (), {"_commit_hash": "test-revision"})()

    def predict(self, pairs, **kwargs):
        self.calls.append((pairs, kwargs))
        if isinstance(self.scores, Exception):
            raise self.scores
        return self.scores


class CrossEncoderRerankerTests(unittest.TestCase):
    def test_empty_candidates_return_without_loading_model(self):
        reranker = CrossEncoderReranker()
        self.assertEqual(reranker.rerank("질문", []), [])
        self.assertEqual(reranker.metadata()["reranker_device"], "not_loaded")

    def test_rerank_preserves_source_and_stable_tie_order(self):
        candidates = [
            {"chunk_id": "a", "article_id": "a", "text": "A", "score": 0.9},
            {"chunk_id": "b", "article_id": "b", "text": "B", "score": 0.8},
            {"chunk_id": "c", "article_id": "c", "text": "C", "score": 0.7},
        ]
        original = copy.deepcopy(candidates)
        model = FakeCrossEncoder([0.1, 0.9, 0.9])
        result = CrossEncoderReranker(model=model).rerank("질문", candidates, top_k=2)

        self.assertEqual(candidates, original)
        self.assertEqual([row["chunk_id"] for row in result], ["b", "c"])
        self.assertEqual(result[0]["retrieval_rank"], 2)
        self.assertEqual(result[0]["retrieval_score"], 0.8)
        self.assertEqual(result[0]["rerank_score"], 0.9)
        self.assertEqual(result[0]["rank"], 1)
        self.assertEqual(result[1]["rank"], 2)
        self.assertEqual(model.calls[0][0], [["질문", "A"], ["질문", "B"], ["질문", "C"]])

    def test_scalar_and_single_column_scores_are_supported(self):
        one = [{"text": "A", "score": 0.2}]
        scalar = CrossEncoderReranker(model=FakeCrossEncoder(0.3)).rerank("q", one)
        column = CrossEncoderReranker(model=FakeCrossEncoder([[0.4]])).rerank("q", one)
        self.assertEqual(scalar[0]["rerank_score"], 0.3)
        self.assertEqual(column[0]["rerank_score"], 0.4)

    def test_model_metadata_uses_loaded_revision(self):
        reranker = CrossEncoderReranker(model=FakeCrossEncoder([]))
        metadata = reranker.metadata()
        self.assertEqual(metadata["reranker_revision"], "test-revision")
        self.assertEqual(metadata["reranker_device"], "cpu")

    def test_invalid_inputs_are_rejected(self):
        valid = [{"text": "본문"}]
        reranker = CrossEncoderReranker(model=FakeCrossEncoder([0.1]))
        for query, candidates, top_k in [
            ("", valid, 1),
            ("  ", valid, 1),
            (None, valid, 1),
            ("q", valid, 0),
            ("q", valid, True),
            ("q", [{}], 1),
            ("q", ["not-a-dict"], 1),
        ]:
            with self.subTest(query=query, candidates=candidates, top_k=top_k):
                with self.assertRaises((ValueError, TypeError)):
                    reranker.rerank(query, candidates, top_k=top_k)

    def test_bad_model_output_is_not_hidden(self):
        candidate = [{"text": "본문"}]
        for scores in ([], [float("nan")], [[0.1, 0.2]], RuntimeError("load failed")):
            with self.subTest(scores=scores):
                reranker = CrossEncoderReranker(model=FakeCrossEncoder(scores))
                with self.assertRaises((ValueError, RuntimeError)):
                    reranker.rerank("q", candidate)


class SearchDBRerankerTests(unittest.TestCase):
    def test_adapter_fetches_wide_candidates_and_returns_top_k(self):
        calls = []
        candidates = [
            {"chunk_id": "a", "text": "A", "score": 0.9},
            {"chunk_id": "b", "text": "B", "score": 0.8},
        ]

        def search_db(**kwargs):
            calls.append(kwargs)
            return candidates

        adapter = SearchDBReranker(
            search_db,
            CrossEncoderReranker(model=FakeCrossEncoder([0.1, 0.9])),
            candidate_k=100,
        )
        result = adapter.search_db("질문", article_ids=["a"], top_k=1, min_score=0.25)
        self.assertEqual([row["chunk_id"] for row in result], ["b"])
        self.assertEqual(calls[0]["top_k"], 100)
        self.assertEqual(calls[0]["article_ids"], ["a"])
        self.assertEqual(calls[0]["min_score"], 0.25)

    def test_current_search_method_is_supported(self):
        candidates = [{"chunk_id": "a", "text": "A", "score": 0.9}]

        class CurrentSearchManager:
            def search(self, **kwargs):
                return candidates

        adapter = SearchDBReranker(
            CurrentSearchManager(),
            CrossEncoderReranker(model=FakeCrossEncoder([0.4])),
        )
        result = adapter.search("질문", top_k=1)
        self.assertEqual(result[0]["rerank_score"], 0.4)
        self.assertEqual(result[0]["rank"], 1)

    def test_latest_evidence_search_query_only_contract_is_supported(self):
        calls = []
        candidates = [
            {"chunk_id": "article", "text": "기사 근거", "score": 0.9},
            {"chunk_id": "briefing", "text": "브리핑 근거", "score": 0.8},
        ]

        class EvidenceSearchManager:
            def search(self, query):
                calls.append(query)
                return candidates

        adapter = SearchDBReranker(
            EvidenceSearchManager(),
            CrossEncoderReranker(model=FakeCrossEncoder([0.1, 0.9])),
            candidate_k=100,
        )
        result = adapter.search("삼성전자 전망")
        self.assertEqual(calls, ["삼성전자 전망"])
        self.assertEqual([row["chunk_id"] for row in result], ["briefing", "article"])

    def test_keyword_filtered_evidence_search_contract_is_supported(self):
        calls = []
        candidates = [{"chunk_id": "article", "text": "기사 근거", "score": 0.9}]

        class EvidenceSearchManager:
            def search(self, query, keyword_article_ids):
                calls.append({
                    "query": query,
                    "keyword_article_ids": keyword_article_ids,
                })
                return candidates

        adapter = SearchDBReranker(
            EvidenceSearchManager(),
            CrossEncoderReranker(model=FakeCrossEncoder([0.4])),
            candidate_k=100,
        )
        result = adapter.search("삼성전자 전망", ["https://article"])

        self.assertEqual(calls, [{
            "query": "삼성전자 전망",
            "keyword_article_ids": ["https://article"],
        }])
        self.assertEqual(result[0]["chunk_id"], "article")
        self.assertEqual(result[0]["rerank_score"], 0.4)

    def test_adapter_empty_candidates_do_not_call_model(self):
        model = FakeCrossEncoder([])
        adapter = SearchDBReranker(
            lambda **kwargs: [], CrossEncoderReranker(model=model), candidate_k=100
        )
        self.assertEqual(adapter.search_db("질문"), [])
        self.assertEqual(model.calls, [])

    def test_adapter_rejects_candidate_k_smaller_than_top_k(self):
        adapter = SearchDBReranker(
            lambda **kwargs: [], CrossEncoderReranker(model=FakeCrossEncoder([])), candidate_k=2
        )
        with self.assertRaises(ValueError):
            adapter.search_db("질문", top_k=3)


if __name__ == "__main__":
    unittest.main()
