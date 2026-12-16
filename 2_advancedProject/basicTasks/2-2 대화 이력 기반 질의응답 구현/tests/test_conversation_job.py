import json
import unittest

from followup import (
    ConversationJobRunner,
    ConversationRuntime,
    resolve_session_id,
)


def rewrite_payload(**values):
    payload = {
        "standalone_question": "반차 사용 신청 기한은 언제까지인가요?",
        "is_followup": True,
        "needs_clarification": False,
        "clarification_question": "",
    }
    payload.update(values)
    return json.dumps(payload, ensure_ascii=False)


def response_payload(question):
    return {
        "question": question,
        "answer": "검증용 답변",
        "answer_lines": [{"text": "검증용 답변", "cites": []}],
        "insufficient": False,
        "sources": [],
        "source_count": 0,
        "chunk_count": 0,
        "keywords": [],
        "queries": [],
        "related_found": 1,
        "validation": {"ok": True, "errors": [], "checked_lines": 1},
        "generation_ms": 1.0,
        "total_ms": 1.0,
        "model": "fake",
        "truncated": False,
        "plain_answer": None,
    }


class ConversationJobRunnerTest(unittest.TestCase):
    def setUp(self):
        self.jobs = {"job-1": {"compare_db": False}}
        self.answer_queries = []
        self.db_queries = []
        self.judged = []

        def set_state(job_id, **values):
            self.jobs[job_id].update(values)

        def answer_question(job_id, query, compare):
            self.answer_queries.append(query)
            rag = {"question": query, "answer": "검증용 답변"}
            info = {"article_ids": [f"article-{len(self.answer_queries)}"]}
            return rag, [], None, info

        def answer_db_only(query):
            self.db_queries.append(query)
            return {"answer": "DB 답변"}, []

        self.namespace = {
            "jobs": self.jobs,
            "_set": set_state,
            "_answer_question": answer_question,
            "_answer_db_only": answer_db_only,
            "_to_ui_payload": lambda rag, retrieved, plain, elapsed, info: response_payload(
                rag["question"]
            ),
            "_db_only_payload": lambda rag, retrieved: {"answer": rag["answer"]},
            "_judge_claim": self._judge,
        }
        self.llm_results = iter([])
        self.runner = ConversationJobRunner.from_namespace(
            self.namespace,
            runtime=ConversationRuntime(),
            rewrite_llm=lambda prompt: next(self.llm_results),
        )

    def _judge(self, query, rag, payload):
        self.judged.append(query)
        return {"verdict": "NONE"}

    def test_followup_uses_same_rewritten_query_for_all_answer_paths(self):
        self.runner.run("job-1", "반차 규정 알려줘", False, "session-a")
        self.llm_results = iter([rewrite_payload()])
        self.jobs["job-1"]["compare_db"] = True

        result = self.runner.run("job-1", "그거 신청 기한은?", False, "session-a")

        expected = "반차 사용 신청 기한은 언제까지인가요?"
        self.assertEqual(self.answer_queries, ["반차 규정 알려줘", expected])
        self.assertEqual(self.db_queries, [expected])
        self.assertEqual(self.judged, ["반차 규정 알려줘", expected])
        self.assertEqual(result["original_question"], "그거 신청 기한은?")
        self.assertEqual(result["search_query"], expected)
        self.assertEqual(result["db_only"], {"answer": "DB 답변"})
        self.assertTrue(result["conversation"]["is_followup"])
        self.assertEqual(result["conversation"]["turn_count"], 2)
        self.assertEqual(self.jobs["job-1"]["status"], "done")

    def test_clarification_skips_search_rag_and_does_not_save_turn(self):
        self.runner.run("job-1", "반차 규정 알려줘", False, "session-a")
        self.llm_results = iter([
            rewrite_payload(
                standalone_question="",
                needs_clarification=True,
                clarification_question="연차와 반차 중 무엇을 말씀하시는 건가요?",
            )
        ])
        self.jobs["job-1"]["compare_db"] = True
        answer_count = len(self.answer_queries)
        db_count = len(self.db_queries)
        judge_count = len(self.judged)

        result = self.runner.run("job-1", "그건 어때?", False, "session-a")

        self.assertEqual(len(self.answer_queries), answer_count)
        self.assertEqual(len(self.db_queries), db_count)
        self.assertEqual(len(self.judged), judge_count)
        self.assertTrue(result["needs_clarification"])
        self.assertEqual(result["answer"], "연차와 반차 중 무엇을 말씀하시는 건가요?")
        self.assertIsNone(result["claim_verdict"])
        self.assertEqual(result["conversation"]["turn_count"], 1)
        self.assertEqual(self.jobs["job-1"]["stage"], "확인 질문 생성 완료")

    def test_session_resolution_supports_legacy_clients_and_rejects_long_ids(self):
        self.assertEqual(resolve_session_id(" session-a ", "job-1"), "session-a")
        self.assertEqual(resolve_session_id("", "job-1"), "job-1")
        self.assertEqual(resolve_session_id(None, "job-1"), "job-1")
        with self.assertRaises(ValueError):
            resolve_session_id("x" * 129, "job-1")
        with self.assertRaises(ValueError):
            resolve_session_id("", "")

    def test_current_namespace_without_db_only_saves_history(self):
        saved = []
        current_namespace = {
            key: value for key, value in self.namespace.items()
            if key not in {"_answer_db_only", "_db_only_payload"}
        }
        current_namespace["save_answer"] = lambda question, result: saved.append(
            (question, result)
        )
        runner = ConversationJobRunner.from_namespace(
            current_namespace,
            runtime=ConversationRuntime(),
            rewrite_llm=lambda prompt: self.fail("첫 질문은 재작성하지 않습니다"),
        )

        result = runner.run("job-1", "최신 서비스 질문", False, "session-current")

        self.assertEqual(result["search_query"], "최신 서비스 질문")
        self.assertEqual(saved, [("최신 서비스 질문", result)])
        self.assertEqual(self.jobs["job-1"]["status"], "done")

    def test_direct_constructor_matches_namespace_adapter(self):
        runner = ConversationJobRunner(
            jobs=self.jobs,
            set_state=self.namespace["_set"],
            answer_question=self.namespace["_answer_question"],
            answer_db_only=self.namespace["_answer_db_only"],
            to_ui_payload=self.namespace["_to_ui_payload"],
            db_only_payload=self.namespace["_db_only_payload"],
            judge_claim=self.namespace["_judge_claim"],
            runtime=ConversationRuntime(),
            rewrite_llm=lambda prompt: self.fail("첫 질문은 재작성 모델을 호출하면 안 됩니다"),
        )
        result = runner.run("job-1", "독립 질문", False, "session-b")
        self.assertEqual(result["search_query"], "독립 질문")
        self.assertEqual(result["conversation"]["turn_count"], 1)


if __name__ == "__main__":
    unittest.main()
