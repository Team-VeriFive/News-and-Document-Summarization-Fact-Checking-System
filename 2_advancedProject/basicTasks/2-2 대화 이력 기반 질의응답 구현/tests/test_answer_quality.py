import json
import unittest

from followup import ConversationJobRunner, ConversationMemory, ConversationRuntime, Turn, rewrite
from followup.answer_quality import (
    guarded_search_plan,
    is_insufficient_answer,
    normalize_rag_result,
)


SENTINEL = "근거 부족: 제공된 문서만으로는 답할 수 없습니다."


class NewSessionClarificationTest(unittest.TestCase):
    def test_ambiguous_company_reference_asks_before_search_and_does_not_save_turn(self):
        jobs = {"job-1": {"compare_db": False}}

        def unexpected(*args, **kwargs):
            self.fail("되묻기 전에 검색·답변·판정을 호출하면 안 됩니다")

        runner = ConversationJobRunner.from_namespace(
            {
                "jobs": jobs,
                "_set": lambda job_id, **values: jobs[job_id].update(values),
                "_answer_question": unexpected,
                "_to_ui_payload": unexpected,
                "_judge_claim": unexpected,
                "save_answer": unexpected,
            },
            runtime=ConversationRuntime(),
            rewrite_llm=lambda prompt: self.fail("이력 없는 질문은 재작성 모델을 호출하면 안 됩니다"),
        )

        result = runner.run("job-1", "그 회사의 최근 주가 전망도 알려줘.", False, "new-session")

        self.assertTrue(result["needs_clarification"])
        self.assertIn("회사명", result["answer"])
        self.assertEqual(result["sources"], [])
        self.assertEqual(result["queries"], [])
        self.assertEqual(result["conversation"]["turn_count"], 0)
        self.assertEqual(jobs["job-1"]["status"], "done")

    def test_independent_question_still_passes_through(self):
        result = rewrite("삼성전자의 최근 주가 전망을 알려줘.")

        self.assertFalse(result.needs_clarification)
        self.assertEqual(result.search_query, "삼성전자의 최근 주가 전망을 알려줘.")

    def test_existing_history_keeps_llm_followup_rewrite(self):
        memory = ConversationMemory()
        memory.add_turn(Turn(user_question="삼성전자 소식 알려줘", answer="관련 기사입니다."))
        payload = json.dumps(
            {
                "standalone_question": "삼성전자의 최근 주가 전망을 알려줘.",
                "is_followup": True,
                "needs_clarification": False,
                "clarification_question": "",
            },
            ensure_ascii=False,
        )

        result = rewrite("그 회사의 최근 주가 전망도 알려줘.", memory, lambda prompt: payload)

        self.assertFalse(result.needs_clarification)
        self.assertTrue(result.is_followup)
        self.assertEqual(result.search_query, "삼성전자의 최근 주가 전망을 알려줘.")


class SearchPlanGuardTest(unittest.TestCase):
    def setUp(self):
        self.config = {"max_queries": 3, "max_keywords": 8}

    def test_non_korean_only_plan_falls_back_to_korean_question(self):
        question = "삼성전자의 최근 주가 전망을 알려줘."
        plan = guarded_search_plan(
            lambda *args: {
                "queries": ["该公司 最近 主股价", "forecast"],
                "keywords": ["该公司", "最近"],
            },
            question,
            self.config,
            generator=object(),
        )

        self.assertEqual(plan["queries"], [question])
        self.assertTrue(plan["keywords"])
        self.assertTrue(all(any("가" <= char <= "힣" for char in word) for word in plan["keywords"]))

    def test_mixed_plan_keeps_only_korean_queries(self):
        plan = guarded_search_plan(
            lambda *args: {
                "queries": ["삼성전자 목표주가 전망", "该公司 股价", "삼성전자 4분기 실적 추정"],
                "keywords": ["该公司"],
            },
            "삼성전자 전망",
            self.config,
            generator=object(),
        )

        self.assertEqual(plan["queries"], ["삼성전자 목표주가 전망", "삼성전자 4분기 실적 추정"])
        self.assertNotIn("该公司", plan["keywords"])


class ForecastCompletenessTest(unittest.TestCase):
    def setUp(self):
        self.evidence = (
            "17일 하나증권은 삼성전자의 4분기 실적 추정치를 하향 조정하면서도 "
            "투자의견 '매수'와 목표주가 40만원을 유지했다."
        )
        self.rag = {
            "question": "삼성전자의 최근 주가 전망은 무엇인가요?",
            "answer": "삼성전자의 주주환원이 주가 하락을 방어할 것으로 전망됩니다. [근거 1]",
            "sources": [{
                "number": 1,
                "snippets": ["주주환원 규모가 확대될 전망이다.\n" + self.evidence],
            }],
            "insufficient_evidence": False,
            "validation": {"auto_checks_ok": True, "errors": [], "checked_lines": 1},
        }

    def test_missing_forecast_facts_are_supplemented_from_verbatim_evidence(self):
        normalized = normalize_rag_result(self.rag, SENTINEL)

        self.assertIn("목표주가 40만원", normalized["answer"])
        self.assertIn("실적 추정치를 하향", normalized["answer"])
        self.assertIn(self.evidence + " [근거 1]", normalized["answer"])
        self.assertTrue(normalized["forecast_evidence_supplemented"])
        self.assertEqual(normalized["validation"]["checked_lines"], 2)
        self.assertEqual(normalized["validation"]["errors"], [])

    def test_existing_complete_answer_is_not_duplicated(self):
        self.rag["answer"] += "\n" + self.evidence + " [근거 1]"
        original = self.rag["answer"]

        normalized = normalize_rag_result(self.rag, SENTINEL)

        self.assertEqual(normalized["answer"], original)
        self.assertNotIn("forecast_evidence_supplemented", normalized)

    def test_public_ui_answer_lines_receive_the_same_verbatim_supplement(self):
        self.rag["answer_lines"] = [{
            "text": "삼성전자의 주주환원이 주가 하락을 방어할 것으로 전망됩니다.",
            "cites": [1],
        }]
        self.rag["insufficient"] = False

        normalized = normalize_rag_result(self.rag, SENTINEL)

        self.assertEqual(len(normalized["answer_lines"]), 2)
        self.assertEqual(normalized["answer_lines"][-1], {
            "text": self.evidence,
            "cites": [1],
        })

    def test_unrelated_or_unsupported_facts_are_not_invented(self):
        self.rag["question"] = "삼성전자의 HBM 공급 확대 소식을 알려줘."
        self.rag["sources"] = [{"number": 1, "snippets": ["HBM 공급이 확대됐다."]}]
        original = self.rag["answer"]

        normalized = normalize_rag_result(self.rag, SENTINEL)

        self.assertEqual(normalized["answer"], original)
        self.assertNotIn("forecast_evidence_supplemented", normalized)


class InsufficientEvidenceTest(unittest.TestCase):
    def test_refusal_paraphrase_is_normalized_to_insufficient(self):
        rag = {
            "answer": "수집한 기사에서는 해당 전망이 확인되지 않아 현재 근거만으로는 단정할 수 없습니다.",
            "insufficient_evidence": False,
        }

        normalized = normalize_rag_result(rag, SENTINEL)

        self.assertTrue(normalized["insufficient_evidence"])
        self.assertTrue(is_insufficient_answer(normalized["answer"], SENTINEL))

    def test_supported_content_with_contrast_is_not_false_positive(self):
        answer = "목표주가는 40만원으로 제시됐습니다. 다만 추가 전망은 확인되지 않아 단정할 수 없습니다."

        self.assertFalse(is_insufficient_answer(answer, SENTINEL))
        rag = {"answer": answer, "insufficient_evidence": False}
        self.assertFalse(normalize_rag_result(rag, SENTINEL)["insufficient_evidence"])


if __name__ == "__main__":
    unittest.main()
