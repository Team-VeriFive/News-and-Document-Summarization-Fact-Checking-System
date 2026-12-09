import json
import unittest

from followup import ConversationRuntime, ServiceAnswer, rag_generator_llm


def payload(**values):
    base = {
        "standalone_question": "반차 사용 신청 기한은 어떻게 되나요?",
        "is_followup": True,
        "needs_clarification": False,
        "clarification_question": "",
    }
    base.update(values)
    return json.dumps(base, ensure_ascii=False)


class ServiceIntegrationTest(unittest.TestCase):
    def test_first_question_uses_existing_answer_fn_and_saves_turn(self):
        runtime = ConversationRuntime()
        seen = []

        def answer_fn(query):
            seen.append(query)
            return ServiceAnswer("연차는 15일입니다.", ["article-1"], {"answer": "raw"})

        result = runtime.ask("session-a", "연차 휴가 규정 알려줘", answer_fn)

        self.assertEqual(seen, ["연차 휴가 규정 알려줘"])
        self.assertEqual(result.payload, {"answer": "raw"})
        turn = runtime.store.get("session-a").turns[0]
        self.assertEqual(turn.answer, "연차는 15일입니다.")
        self.assertEqual(turn.retrieved_doc_ids, ["article-1"])

    def test_followup_uses_rewritten_query_and_preserves_original_question(self):
        runtime = ConversationRuntime()
        runtime.ask(
            "session-a",
            "연차 휴가 규정 알려줘",
            lambda query: ServiceAnswer("15일입니다.", ["article-1"]),
        )
        seen = []

        def answer_fn(query):
            seen.append(query)
            return ServiceAnswer("3일 전까지 신청합니다.", ["article-2", "article-2"])

        result = runtime.ask(
            "session-a",
            "그거 신청 기한이 어떻게 돼?",
            answer_fn,
            llm_fn=lambda prompt: payload(),
        )

        self.assertEqual(seen, ["반차 사용 신청 기한은 어떻게 되나요?"])
        self.assertTrue(result.is_followup)
        self.assertEqual(result.original_question, "그거 신청 기한이 어떻게 돼?")
        self.assertEqual(result.retrieved_doc_ids, ["article-2"])
        turns = runtime.store.get("session-a").turns
        self.assertEqual(turns[-1].standalone_question, "반차 사용 신청 기한은 어떻게 되나요?")
        self.assertIn("연차 휴가 규정 알려줘", runtime.store.get("session-a").history_text())

    def test_clarification_skips_search_and_does_not_add_turn(self):
        runtime = ConversationRuntime()
        runtime.ask("session-a", "연차 알려줘", lambda query: ServiceAnswer("15일입니다."))
        called = []

        def answer_fn(query):
            called.append(query)
            return ServiceAnswer("호출되면 안 됨")

        result = runtime.ask(
            "session-a",
            "그거 얼마야?",
            answer_fn,
            llm_fn=lambda prompt: payload(
                standalone_question="",
                needs_clarification=True,
                clarification_question="연차와 반차 중 무엇을 말씀하시는 건가요?",
            ),
        )

        self.assertTrue(result.needs_clarification)
        self.assertEqual(called, [])
        self.assertEqual(len(runtime.store.get("session-a").turns), 1)

    def test_sessions_are_isolated_and_reset(self):
        runtime = ConversationRuntime()
        runtime.ask("a", "연차 알려줘", lambda query: ServiceAnswer("15일"))
        runtime.ask("b", "반차 알려줘", lambda query: ServiceAnswer("반나절"))

        self.assertEqual(runtime.store.get("a").turns[0].answer, "15일")
        self.assertEqual(runtime.store.get("b").turns[0].answer, "반나절")
        runtime.reset("a")
        self.assertEqual(runtime.store.get("a").turns, [])
        self.assertEqual(len(runtime.store.get("b").turns), 1)

    def test_failed_service_call_is_not_saved(self):
        runtime = ConversationRuntime()

        def fail(query):
            raise RuntimeError("수집 실패")

        with self.assertRaises(RuntimeError):
            runtime.ask("session-a", "연차 알려줘", fail)
        self.assertEqual(runtime.store.get("session-a").turns, [])

    def test_blank_session_id_is_rejected(self):
        runtime = ConversationRuntime()
        with self.assertRaises(ValueError):
            runtime.ask("", "질문", lambda query: ServiceAnswer("답변"))

    def test_rag_generator_adapter_uses_existing_generate_method(self):
        class FakeGenerator:
            def _generate(self, messages):
                self.messages = messages
                return payload(), {"tokens": 10}

        generator = FakeGenerator()
        raw = rag_generator_llm(generator)("프롬프트")
        self.assertEqual(json.loads(raw)["standalone_question"], "반차 사용 신청 기한은 어떻게 되나요?")
        self.assertEqual(generator.messages, [{"role": "user", "content": "프롬프트"}])

    def test_rewrite_model_failure_falls_back_without_stopping_service(self):
        runtime = ConversationRuntime()
        runtime.ask("session-a", "반차 규정 알려줘", lambda query: ServiceAnswer("반차 규정입니다."))
        seen = []

        def fail_llm(prompt):
            raise RuntimeError("모델 호출 실패")

        result = runtime.ask(
            "session-a",
            "신청 기한은?",
            lambda query: ServiceAnswer("3일 전입니다.") if not seen.append(query) else None,
            llm_fn=fail_llm,
        )

        self.assertTrue(result.used_fallback)
        self.assertEqual(seen, ["신청 기한은?"])
        self.assertEqual(result.answer, "3일 전입니다.")


if __name__ == "__main__":
    unittest.main()
