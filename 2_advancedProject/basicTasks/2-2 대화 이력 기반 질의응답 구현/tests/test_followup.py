import json
import tempfile
import unittest
from pathlib import Path

from followup import ConversationMemory, SessionStore, Turn, rewrite
from followup.evaluation import CASES, run_evaluation


def make_memory() -> ConversationMemory:
    memory = ConversationMemory(max_turns=3)
    memory.add_turn(Turn(user_question="연차 휴가 규정 알려줘", answer="15일입니다."))
    return memory


def llm_returning(payload: str):
    return lambda prompt: payload


class MemoryTest(unittest.TestCase):
    def test_sliding_window_keeps_recent_turns(self):
        memory = ConversationMemory(max_turns=3)
        for index in range(5):
            memory.add_turn(Turn(user_question=f"질문{index}", answer=f"답변{index}"))
        self.assertEqual(len(memory.turns), 3)
        self.assertEqual(memory.turns[0].user_question, "질문2")
        self.assertIn("질문4", memory.history_text())
        self.assertNotIn("질문0", memory.history_text())

    def test_last_doc_ids(self):
        memory = make_memory()
        self.assertEqual(memory.last_doc_ids(), [])
        memory.add_turn(Turn(user_question="반차는?", retrieved_doc_ids=["doc1", "doc2"]))
        self.assertEqual(memory.last_doc_ids(), ["doc1", "doc2"])

    def test_sessions_are_isolated(self):
        store = SessionStore()
        store.get("a").add_turn(Turn(user_question="질문a"))
        self.assertEqual(len(store.get("a").turns), 1)
        self.assertEqual(len(store.get("b").turns), 0)


class RewriteTest(unittest.TestCase):
    def test_no_history_passthrough(self):
        result = rewrite("연차는 며칠이야?")
        self.assertEqual(result.search_query, "연차는 며칠이야?")
        self.assertFalse(result.used_fallback)

    def test_followup_rewritten(self):
        payload = '{"standalone_question": "연차와 반차 규정의 차이는?", "is_followup": true, "needs_clarification": false, "clarification_question": ""}'
        result = rewrite("그럼 반차는?", make_memory(), llm_returning(payload))
        self.assertEqual(result.search_query, "연차와 반차 규정의 차이는?")
        self.assertTrue(result.is_followup)
        self.assertFalse(result.used_fallback)

    def test_changed_followup_is_marked_even_if_model_omits_flag(self):
        payload = '{"standalone_question": "연차와 반차 규정의 차이는?", "is_followup": false, "needs_clarification": false, "clarification_question": ""}'
        result = rewrite("그럼 반차는?", make_memory(), llm_returning(payload))
        self.assertEqual(result.search_query, "연차와 반차 규정의 차이는?")
        self.assertTrue(result.is_followup)

    def test_m02_restores_half_day_leave(self):
        memory = ConversationMemory()
        memory.add_turn(Turn(user_question="연차 휴가 규정 알려줘", answer="15일입니다."))
        memory.add_turn(Turn(user_question="그럼 반차는?", answer="반차는 연차에서 차감됩니다."))
        payload = '{"standalone_question": "반차 사용 신청 기한은 어떻게 되나요?", "is_followup": true, "needs_clarification": false, "clarification_question": ""}'
        result = rewrite("그거 신청 기한이 어떻게 돼?", memory, llm_returning(payload))
        self.assertEqual(result.search_query, "반차 사용 신청 기한은 어떻게 되나요?")
        self.assertIn("반차", result.search_query)

    def test_new_topic_passthrough(self):
        payload = '{"standalone_question": "부산 여행 맛집 추천해줘", "is_followup": false, "needs_clarification": false, "clarification_question": ""}'
        result = rewrite("부산 여행 맛집 추천해줘", make_memory(), llm_returning(payload))
        self.assertEqual(result.search_query, "부산 여행 맛집 추천해줘")
        self.assertFalse(result.is_followup)

    def test_clarification_requested(self):
        payload = '{"standalone_question": "", "is_followup": true, "needs_clarification": true, "clarification_question": "연차와 반차 중 무엇을 말씀하시는 건가요?"}'
        result = rewrite("그거 얼마야?", make_memory(), llm_returning(payload))
        self.assertTrue(result.needs_clarification)
        self.assertIn("연차", result.clarification_question)

    def test_broken_json_falls_back_to_original(self):
        result = rewrite("그럼 반차는?", make_memory(), llm_returning("JSON이 아닌 응답"))
        self.assertEqual(result.search_query, "그럼 반차는?")
        self.assertTrue(result.used_fallback)

    def test_hallucinated_long_rewrite_falls_back(self):
        payload = '{"standalone_question": "' + "아" * 500 + '", "is_followup": true, "needs_clarification": false, "clarification_question": ""}'
        result = rewrite("반차는?", make_memory(), llm_returning(payload))
        self.assertEqual(result.search_query, "반차는?")
        self.assertTrue(result.used_fallback)

    def test_no_llm_falls_back(self):
        result = rewrite("그럼 반차는?", make_memory())
        self.assertEqual(result.search_query, "그럼 반차는?")
        self.assertTrue(result.used_fallback)


class EvaluationTest(unittest.TestCase):
    def test_same_five_cases_are_saved_with_latency(self):
        def fake_llm(prompt: str) -> str:
            question = prompt.split("[마지막 질문]\n", 1)[1]
            return json.dumps(
                {
                    "standalone_question": question,
                    "is_followup": False,
                    "needs_clarification": False,
                    "clarification_question": "",
                },
                ensure_ascii=False,
            )

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "rows.jsonl"
            rows = run_evaluation(fake_llm, "fake", output, "단위 테스트")
            saved = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]

        self.assertEqual(len(rows), len(CASES))
        self.assertEqual(len(saved), len(CASES))
        self.assertEqual([row["question_id"] for row in saved], ["M01", "M02", "M03", "M04", "M05"])
        self.assertTrue(all("latency_sec" in row for row in saved))


if __name__ == "__main__":
    unittest.main()
