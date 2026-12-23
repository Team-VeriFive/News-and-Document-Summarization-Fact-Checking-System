from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from reranking.evaluation import (
    BASELINE_GROUPS,
    EvalCase,
    baseline_group,
    build_effectiveness_summary,
    compare_metrics,
    deduplicate_articles,
    effectiveness_from_detail,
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


def detail(before, after, *, retrieval_ms=100, rerank_ms=200, total_ms=300):
    return {
        "before_first_gold_rank": before,
        "after_first_gold_rank": after,
        "retrieval_ms": retrieval_ms,
        "rerank_ms": rerank_ms,
        "total_ms": total_ms,
    }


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

    def test_baseline_groups_cover_every_original_rank(self):
        observed = [baseline_group(rank) for rank in (1, 2, 3, 4, 10, 11, 100, None)]
        self.assertEqual(
            observed,
            [
                "already_top1",
                "top2_3",
                "top2_3",
                "rank4_10",
                "rank4_10",
                "rank11_plus",
                "rank11_plus",
                "candidate_miss",
            ],
        )
        self.assertEqual(set(observed), set(BASELINE_GROUPS))

    def test_top3_only_gain_is_not_hard_case_evidence(self):
        result = effectiveness_from_detail([
            detail(1, 1),
            detail("2", "1"),
            detail(3, 3),
        ])
        self.assertEqual(result["question_count"], 3)
        self.assertEqual(result["improved_count"], 1)
        self.assertEqual(result["unchanged_count"], 2)
        self.assertEqual(result["top3_only_improvement_count"], 1)
        self.assertEqual(result["hard_case_count"], 0)
        self.assertEqual(result["evidence_status"], "insufficient_hard_cases")
        self.assertEqual(result["mean_rerank_ms"], 200)
        report = build_effectiveness_summary(result)
        self.assertIn("실효성 입증 근거가 아니며", report)
        self.assertIn("독립 평가 문항을 추가", report)

    def test_hard_case_gain_and_worsening_are_reported(self):
        result = effectiveness_from_detail([
            detail(4, 1),
            detail(11, 2),
            detail(5, 8),
            detail(1, 1),
        ])
        self.assertEqual(result["hard_case_count"], 3)
        self.assertEqual(result["hard_improved_count"], 2)
        self.assertEqual(result["hard_worsened_count"], 1)
        self.assertEqual(result["worsened_count"], 1)
        self.assertEqual(result["evidence_status"], "hard_case_improvement_observed")
        self.assertIn("악화 문항과 추가 지연", build_effectiveness_summary(result))

    def test_hard_cases_without_gain_support_removal_review(self):
        result = effectiveness_from_detail([
            detail(4, 4),
            detail(12, 15),
            detail(2, 1),
        ])
        self.assertEqual(result["hard_case_count"], 2)
        self.assertEqual(result["hard_improved_count"], 0)
        self.assertEqual(result["hard_worsened_count"], 1)
        self.assertEqual(result["evidence_status"], "no_hard_case_improvement")
        self.assertIn("제거 또는 조건적 적용", build_effectiveness_summary(result))

    def test_candidate_miss_is_separate_from_reranking_effect(self):
        result = effectiveness_from_detail([
            detail(None, None),
            detail("", ""),
            detail(None, 4),
            detail(4, 1),
        ])
        self.assertEqual(result["candidate_miss_count"], 3)
        self.assertEqual(result["candidate_miss_recovered_count"], 1)
        self.assertEqual(result["candidate_hit_count"], 1)
        self.assertEqual(result["hard_case_count"], 1)
        groups = {row["baseline_group"]: row for row in result["groups"]}
        self.assertEqual(groups["candidate_miss"]["question_count"], 3)
        self.assertEqual(groups["candidate_miss"]["improved_count"], 1)
        self.assertEqual(groups["rank4_10"]["question_count"], 1)
        self.assertIn("기존 검색의 재현율 문제", build_effectiveness_summary(result))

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
        self.assertEqual(row["baseline_group"], "top2_3")
        self.assertEqual(row["rank_outcome"], "improved")
        self.assertEqual(row["missing_gold_article_ids"], "missing")
        self.assertEqual(row["n_gold_in_db"], 1)
        self.assertEqual(search_calls[0]["top_k"], 100)
        self.assertEqual(result["metrics"][1]["Hit@1"], 1.0)
        self.assertEqual(result["effectiveness"]["evidence_status"], "insufficient_hard_cases")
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

    def test_results_are_saved_as_csv_jsonl_and_summaries(self):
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
            with paths["by_baseline"].open(encoding="utf-8-sig", newline="") as handle:
                self.assertEqual(len(list(csv.DictReader(handle))), len(BASELINE_GROUPS))
            lines = paths["rankings"].read_text(encoding="utf-8").splitlines()
            self.assertEqual(json.loads(lines[0])["question_id"], "T01")
            summary = paths["summary"].read_text(encoding="utf-8")
            self.assertIn("Hit@1", summary)
            self.assertIn("fake-rev", summary)
            self.assertIn("모든 정답 URL", summary)
            effectiveness = paths["effectiveness"].read_text(encoding="utf-8")
            self.assertIn("Reranker 유지·제거 판정 리포트", effectiveness)
            self.assertIn("재정렬 추가 평균", effectiveness)


if __name__ == "__main__":
    unittest.main()
