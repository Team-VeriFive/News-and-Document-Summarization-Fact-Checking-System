from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from reranking.evaluation import (
    EvalCase,
    compare_metrics,
    deduplicate_articles,
    evaluate_cases,
    first_gold_rank,
    load_eval_set,
    metrics_for_ranks,
    save_evaluation_results,
)


TASK_ROOT = Path(__file__).resolve().parents[1]


class ReverseReranker:
    def rerank(self, query, candidates, top_k):
        output = []
        for original_rank, candidate in enumerate(candidates, 1):
            item = dict(candidate)
            item["retrieval_rank"] = original_rank
            item["retrieval_score"] = candidate.get("score")
            item["rerank_score"] = float(original_rank)
            output.append(item)
        output.reverse()
        for rank, item in enumerate(output[:top_k], 1):
            item["rank"] = rank
        return output[:top_k]


class EvaluationTests(unittest.TestCase):
    def test_team_eval_set_has_sixteen_cases(self):
        cases = load_eval_set(TASK_ROOT / "eval_set.csv")
        self.assertEqual(len(cases), 16)
        self.assertEqual(cases[0].question_id, "Q01")
        self.assertEqual(cases[-1].question_id, "Q16")
        self.assertEqual(len({case.question_id for case in cases}), 16)
        self.assertTrue(all(case.gold_article_ids for case in cases))

    def test_article_deduplication_keeps_highest_ranked_chunk(self):
        rows = [
            {"article_id": "a", "chunk_id": "a-1"},
            {"article_id": "b", "chunk_id": "b-1"},
            {"article_id": "a", "chunk_id": "a-2"},
        ]
        self.assertEqual(
            [row["chunk_id"] for row in deduplicate_articles(rows)],
            ["a-1", "b-1"],
        )
        self.assertEqual(first_gold_rank(deduplicate_articles(rows), ["a"]), 1)

    def test_hit_and_mrr_use_first_relevant_article(self):
        metrics = metrics_for_ranks([1, None, 3, 11])
        self.assertEqual(metrics["Hit@1"], 0.25)
        self.assertEqual(metrics["Hit@3"], 0.5)
        self.assertEqual(metrics["Hit@5"], 0.5)
        self.assertEqual(metrics["Hit@10"], 0.5)
        self.assertAlmostEqual(metrics["MRR@10"], 1 / 3)

    def test_compare_metrics_includes_after_minus_before(self):
        rows = [
            {"before_first_gold_rank": 2, "after_first_gold_rank": 1},
            {"before_first_gold_rank": None, "after_first_gold_rank": 4},
        ]
        metrics = {row["method"]: row for row in compare_metrics(rows)}
        self.assertEqual(metrics["before"]["Hit@1"], 0)
        self.assertEqual(metrics["after"]["Hit@1"], 0.5)
        self.assertEqual(metrics["delta(after-before)"]["Hit@3"], 0)

    def test_evaluation_uses_same_candidates_and_reports_missing_gold(self):
        case = EvalCase("T01", "테스트 질문", ("b", "missing"))
        candidates = [
            {"article_id": "a", "chunk_id": "a-1", "text": "A", "score": 0.9},
            {"article_id": "b", "chunk_id": "b-1", "text": "B", "score": 0.8},
            {"article_id": "b", "chunk_id": "b-2", "text": "B2", "score": 0.7},
        ]
        search_calls = []

        def search_db(**kwargs):
            search_calls.append(kwargs)
            return candidates

        result = evaluate_cases(
            [case],
            search_db,
            ReverseReranker(),
            candidate_k=100,
            min_score=0.2,
            available_article_ids={"a", "b"},
            metadata={"reranker_model": "fake"},
        )
        row = result["detail"][0]
        self.assertEqual(row["before_first_gold_rank"], 2)
        self.assertEqual(row["after_first_gold_rank"], 1)
        self.assertEqual(row["rank_change_positive_is_improvement"], 1)
        self.assertEqual(row["missing_gold_article_ids"], "missing")
        self.assertEqual(row["n_gold_in_db"], 1)
        self.assertEqual(search_calls[0]["top_k"], 100)
        self.assertEqual(result["metrics"][1]["Hit@1"], 1.0)
        self.assertEqual(result["metadata"]["questions_with_missing_gold"], 1)
        self.assertEqual(result["rankings"][0]["before"][0]["article_id"], "a")
        self.assertEqual(result["rankings"][0]["after"][0]["article_id"], "b")

    def test_model_failure_is_not_silently_hidden(self):
        class BrokenReranker:
            def rerank(self, *args, **kwargs):
                raise RuntimeError("rerank failed")

        with self.assertRaises(RuntimeError):
            evaluate_cases(
                [EvalCase("T01", "q", ("a",))],
                lambda **kwargs: [{"article_id": "a", "text": "A"}],
                BrokenReranker(),
            )

    def test_results_are_saved_as_csv_jsonl_and_summary(self):
        result = evaluate_cases(
            [EvalCase("T01", "테스트", ("a",))],
            lambda **kwargs: [{"article_id": "a", "chunk_id": "a-1", "text": "A", "score": 1.0}],
            ReverseReranker(),
            available_article_ids={"a"},
            metadata={"run_started_at": "test-time", "reranker_revision": "fake-rev"},
        )
        with tempfile.TemporaryDirectory() as directory:
            paths = save_evaluation_results(result, directory)
            self.assertTrue(all(path.is_file() for path in paths.values()))
            with paths["metrics"].open(encoding="utf-8-sig", newline="") as handle:
                self.assertEqual(len(list(csv.DictReader(handle))), 3)
            lines = paths["rankings"].read_text(encoding="utf-8").splitlines()
            self.assertEqual(json.loads(lines[0])["question_id"], "T01")
            summary = paths["summary"].read_text(encoding="utf-8")
            self.assertIn("Hit@1", summary)
            self.assertIn("fake-rev", summary)
            self.assertIn("모든 정답 URL", summary)


if __name__ == "__main__":
    unittest.main()
