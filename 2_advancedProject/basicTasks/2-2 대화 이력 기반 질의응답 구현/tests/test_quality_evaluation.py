import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

from followup.quality_evaluation import (
    answer_cases_for_evaluator,
    fixed_pool_search_factory,
    load_multiturn_cases,
    run_paired_search_evaluation,
    write_paired_answer_outputs,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluation"))
import answer_evaluator  # noqa: E402
import compare_search_runs  # noqa: E402
import search_evaluator  # noqa: E402

SENTINEL = "근거 부족: 제공된 문서만으로는 답할 수 없습니다."


def case(question_id="F01", label_status="human_reviewed", split="holdout"):
    return {
        "question_id": question_id,
        "split": split,
        "label_status": label_status,
        "history": [{"user": "삼성전자 소식 알려줘", "assistant": "관련 기사입니다."}],
        "question": "그 회사 전망은?",
        "gold_standalone": "삼성전자 주가 전망은?",
        "gold_answerable": True,
        "relevant_doc_ids": ["doc-gold"],
        "required_facts": [],
        "must_not_include": [],
        "category": "entity_reference",
    }


def rewrite_payload(prompt):
    question = prompt.split("[마지막 질문]\n", 1)[1]
    standalone = "삼성전자 주가 전망은?" if question == "그 회사 전망은?" else question
    return json.dumps({
        "standalone_question": standalone,
        "is_followup": standalone != question,
        "needs_clarification": False,
        "clarification_question": "",
    }, ensure_ascii=False)


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines()]


class CaseValidationTest(unittest.TestCase):
    def test_reviewed_case_requires_independent_split(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.jsonl"
            path.write_text(json.dumps(case(split="unassigned"), ensure_ascii=False) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "split"):
                load_multiturn_cases(path)

    def test_duplicate_question_id_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.jsonl"
            path.write_text(
                json.dumps(case(), ensure_ascii=False) + "\n"
                + json.dumps(case(), ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "중복"):
                load_multiturn_cases(path)

    def test_blank_relevant_doc_id_is_rejected(self):
        invalid = case()
        invalid["relevant_doc_ids"] = [""]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.jsonl"
            path.write_text(json.dumps(invalid, ensure_ascii=False) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "relevant_doc_ids"):
                load_multiturn_cases(path)

    def test_answer_cases_exclude_draft(self):
        rows = answer_cases_for_evaluator([
            case("reviewed"), case("draft", label_status="draft", split="unassigned")
        ])
        self.assertEqual([row["question_id"] for row in rows], ["reviewed"])


class PairedSearchEvaluationTest(unittest.TestCase):
    def test_same_pool_and_only_reviewed_cases_are_scored(self):
        cases = [
            case("F01"),
            case("F02", label_status="ai_prelabel", split="development"),
        ]
        prepared = []
        queries = []

        def factory(current):
            prepared.append(current["question_id"])

            def search(query):
                queries.append((current["question_id"], query))
                doc_id = "doc-gold" if "삼성전자" in query else "doc-other"
                return [{"chunk_id": doc_id, "text": "근거", "score": 0.9}]

            return search

        with tempfile.TemporaryDirectory() as directory:
            metadata = run_paired_search_evaluation(
                cases, rewrite_payload, factory, directory,
                run_metadata={"commit": "test-commit", "search": "fake"},
            )
            original = read_jsonl(Path(directory) / "original_results.jsonl")
            rewritten = read_jsonl(Path(directory) / "rewritten_results.jsonl")
            raw = read_jsonl(Path(directory) / "paired_raw.jsonl")
            review = read_jsonl(Path(directory) / "review_queue.jsonl")
            comparison = compare_search_runs.compare_runs(
                Path(directory) / "search_cases.jsonl",
                [
                    ("original", Path(directory) / "original_results.jsonl"),
                    ("rewritten", Path(directory) / "rewritten_results.jsonl"),
                ],
                (1, 3, 5),
            )

        self.assertEqual(prepared, ["F01", "F02"])
        self.assertEqual(queries[:2], [
            ("F01", "그 회사 전망은?"), ("F01", "삼성전자 주가 전망은?")
        ])
        self.assertEqual(len(raw), 2)
        self.assertEqual(len(original), 1)
        self.assertEqual(len(rewritten), 1)
        self.assertEqual(len(review), 1)
        self.assertEqual(metadata["summary"]["search_scored_question_count"], 1)
        self.assertEqual(original[0]["ranked_doc_ids"], ["doc-other"])
        self.assertEqual(rewritten[0]["ranked_doc_ids"], ["doc-gold"])
        self.assertEqual(comparison["comparison"][0]["hit@1"], 0.0)
        self.assertEqual(comparison["comparison"][1]["hit@1"], 1.0)
        self.assertEqual(metadata["run"]["commit"], "test-commit")

    def test_empty_result_is_scored_zero_without_dummy_id(self):
        with tempfile.TemporaryDirectory() as directory:
            run_paired_search_evaluation(
                [case()], rewrite_payload, lambda current: lambda query: [], directory
            )
            results_path = Path(directory) / "original_results.jsonl"
            saved = read_jsonl(results_path)
            report = search_evaluator.evaluate(
                search_evaluator.load_cases(Path(directory) / "search_cases.jsonl"),
                search_evaluator.load_results(results_path),
            )

        self.assertEqual(saved[0]["ranked_doc_ids"], [])
        self.assertEqual(report["summary"]["hit@1"], 0.0)
        self.assertEqual(report["failures"][0]["failure_type"], "no_relevant_hit")

    def test_clarification_skips_search_and_keeps_empty_rank(self):
        payload = json.dumps({
            "standalone_question": "",
            "is_followup": True,
            "needs_clarification": True,
            "clarification_question": "어떤 회사인가요?",
        }, ensure_ascii=False)
        with tempfile.TemporaryDirectory() as directory:
            metadata = run_paired_search_evaluation(
                [case()], lambda prompt: payload,
                lambda current: self.fail("되묻기에서는 검색하면 안 됩니다"), directory,
            )
            raw = read_jsonl(Path(directory) / "paired_raw.jsonl")[0]
            original = read_jsonl(Path(directory) / "original_results.jsonl")[0]

        self.assertEqual(metadata["summary"]["clarification_count"], 1)
        self.assertEqual(original["ranked_doc_ids"], [])
        self.assertIsNone(original["latency_ms"])
        self.assertEqual(raw["original"]["skipped_reason"], "needs_clarification")

    def test_search_exception_is_preserved_as_empty_result(self):
        def broken(query):
            raise RuntimeError("database unavailable")

        with tempfile.TemporaryDirectory() as directory:
            metadata = run_paired_search_evaluation(
                [case()], rewrite_payload, lambda current: broken, directory
            )
            raw = read_jsonl(Path(directory) / "paired_raw.jsonl")[0]

        self.assertIn("database unavailable", raw["original"]["error"])
        self.assertEqual(raw["original"]["ranked_doc_ids"], [])
        self.assertEqual(metadata["summary"]["search_error_count"], 2)

    def test_service_adapter_collects_once_and_reuses_article_ids(self):
        calls = []

        class Pipeline:
            def run(self, query, qid):
                calls.append(("collect", query, qid))
                return {"article_ids": ["url-1", "url-2"]}

        class Manager:
            def search(self, query, article_ids):
                calls.append(("search", query, list(article_ids)))
                return []

        factory = fixed_pool_search_factory({
            "pipeline": Pipeline(), "vector_search_manager": Manager()
        })
        search = factory(case())
        search("원문")
        search("재작성")

        self.assertEqual(calls[0], ("collect", "그 회사 전망은?", "quality-eval:F01"))
        self.assertEqual(calls[1:], [
            ("search", "원문", ["url-1", "url-2"]),
            ("search", "재작성", ["url-1", "url-2"]),
        ])


class PairedAnswerEvaluationTest(unittest.TestCase):
    def rag(self):
        return {
            "question": "삼성전자의 최근 주가 전망은 무엇인가요?",
            "answer": "주주환원이 주가 하락을 방어할 것으로 전망됩니다. [근거 7]",
            "sources": [
                {"number": 3, "chunk_id": "other", "snippets": ["다른 근거입니다."]},
                {"number": 7, "chunk_id": "gold", "title": "증권 기사", "snippets": [
                    "17일 하나증권은 삼성전자의 4분기 실적 추정치를 하향 조정하면서도 "
                    "투자의견 '매수'와 목표주가 40만원을 유지했다."
                ]},
            ],
            "insufficient_evidence": False,
            "validation": {"errors": [], "checked_lines": 1},
        }

    def test_before_after_share_context_and_remap_source_numbers(self):
        original = self.rag()
        snapshot = copy.deepcopy(original)
        with tempfile.TemporaryDirectory() as directory:
            metadata = write_paired_answer_outputs(
                [{"question_id": "A01", "rag": original}], directory
            )
            before_path = Path(directory) / "before_outputs.jsonl"
            after_path = Path(directory) / "after_outputs.jsonl"
            before = read_jsonl(before_path)[0]
            after = read_jsonl(after_path)[0]
            paired = read_jsonl(Path(directory) / "paired_answers.jsonl")[0]
            cases_path = Path(directory) / "answer_cases.jsonl"
            cases_path.write_text(json.dumps({
                "question_id": "A01", "question": original["question"],
                "gold_answerable": True, "required_facts": ["목표주가 40만원"],
                "must_not_include": [],
            }, ensure_ascii=False) + "\n", encoding="utf-8")
            before_report = answer_evaluator.evaluate(
                answer_evaluator.load_cases(cases_path),
                answer_evaluator.load_outputs(before_path),
            )
            after_report = answer_evaluator.evaluate(
                answer_evaluator.load_cases(cases_path),
                answer_evaluator.load_outputs(after_path),
            )

        self.assertEqual(original, snapshot)
        self.assertEqual(before["citations"], [2])
        self.assertEqual(after["citations"], [2])
        self.assertEqual(before["contexts"], after["contexts"])
        self.assertIn("목표주가 40만원", after["answer"])
        self.assertNotIn("목표주가 40만원", before["answer"])
        self.assertEqual(before_report["summary"]["required_fact_recall"], 0.0)
        self.assertEqual(after_report["summary"]["required_fact_recall"], 1.0)
        self.assertEqual(after_report["summary"]["numeric_support_rate"], 1.0)
        self.assertEqual(metadata["summary"]["changed_answer_count"], 1)
        self.assertTrue(paired["forecast_evidence_supplemented"])

    def test_low_level_rag_uses_matching_retrieved_chunk_text(self):
        evidence = self.rag()["sources"][1]["snippets"][0]
        rag = {
            "question": "삼성전자의 최근 주가 전망은 무엇인가요?",
            "answer": "주주환원이 방어 역할을 할 것으로 보입니다. [근거 1]",
            "sources": [{"number": 1, "chunk_ids": ["chunk-1"], "url": "https://example.test/1"}],
            "insufficient_evidence": False,
        }
        retrieved = [{"chunk_id": "chunk-1", "text": evidence}]
        with tempfile.TemporaryDirectory() as directory:
            write_paired_answer_outputs([
                {"question_id": "A03", "rag": rag, "retrieved": retrieved}
            ], directory)
            after = read_jsonl(Path(directory) / "after_outputs.jsonl")[0]

        self.assertEqual(after["contexts"][0]["text"], evidence)
        self.assertIn("목표주가 40만원", after["answer"])
        self.assertNotIn("snippets", rag["sources"][0])

    def test_refusal_paraphrase_changes_only_normalized_status(self):
        rag = {
            "question": "관련 전망을 알려줘",
            "answer": "제공된 문서만으로는 해당 전망이 확인되지 않아 답할 수 없습니다.",
            "sources": [], "insufficient_evidence": False,
        }
        with tempfile.TemporaryDirectory() as directory:
            write_paired_answer_outputs([{"question_id": "A02", "rag": rag}], directory)
            before = read_jsonl(Path(directory) / "before_outputs.jsonl")[0]
            after = read_jsonl(Path(directory) / "after_outputs.jsonl")[0]

        self.assertEqual(before["status"], "answered")
        self.assertEqual(after["status"], "insufficient")
        self.assertEqual(before["answer"], after["answer"])


if __name__ == "__main__":
    unittest.main()
