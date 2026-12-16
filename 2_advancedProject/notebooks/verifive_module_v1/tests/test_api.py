"""표현 계층(api)과 조립(app) 시험."""
import ast
import importlib.util
import os
import unittest
from unittest import mock

from tests import notebook
from tests.fakes import FakeDatabase, FakeEmbeddingModel
from verifive import domain
from verifive.api import JobManager, load_index_html, to_ui_payload
from verifive.pipeline import AnswerResult
from verifive.settings import AskConfig

HAS_FASTAPI = importlib.util.find_spec("fastapi") is not None

RAG = {
    "question": "질문", "answer": "수출이 늘었습니다. [근거 1] [근거 1]\n지원합니다. [근거 2]\n인용 없는 줄",
    "sources": [{"number": 1, "title": "제목1", "press": "미확인", "published_at": "2026-12-01T09:30:00",
                 "url": "u1", "chunk_ids": ["c1", "c9"]},
                {"number": 2, "title": None, "press": "언론", "published_at": "미확인", "url": None, "chunk_ids": ["c2"]}],
    "insufficient_evidence": False,
    "generation": {"generation_time_ms": 12.5, "model": "m", "truncated": True},
    "validation": {"auto_checks_ok": False, "errors": ["e"], "checked_lines": 3},
}
RETRIEVED = [{"chunk_id": "c1", "text": "가" * 300}, {"chunk_id": "c2", "text": " 짧은 구절 "}]
INFO = {"keywords": ["k1", "k2"], "queries": ["q"], "found": 2, "failed": ["x"]}


def cell23_namespace():
    c23 = notebook.cell_source("# cell 23.")
    wanted = {"ASK_CONFIG", "SNIPPET_CHARS", "HTML", "_fmt_date", "_answer_lines", "_to_ui_payload"}
    nodes = [n for n in ast.parse(c23).body
             if (isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in wanted)
             or (isinstance(n, ast.FunctionDef) and n.name in wanted)]
    ns = {"CITATION_BLOCK": domain.CITATION_BLOCK, "CITATION": domain.CITATION}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<notebook cell 23>", "exec"), ns)
    return ns


@unittest.skipUnless(notebook.available(), "원본 노트북 없음")
class PayloadParityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nb = cell23_namespace()

    def test_payload_same_as_notebook(self):
        insufficient_rag = {**RAG, "insufficient_evidence": True, "generation": None}
        cases = [
            (RAG, RETRIEVED, {"answer": "일반"}, INFO),
            (insufficient_rag, [], None, {**INFO, "found": 0}),        # 검색 결과 없음 + 수집 0건
            (insufficient_rag, [], None, INFO),                        # 수집했지만 유사도 미달
            (insufficient_rag, RETRIEVED, None, INFO),                 # 모델이 근거 부족 판단
            ({}, [], None, {}),
        ]
        for rag, retrieved, plain, info in cases:
            with self.subTest(insufficient=rag.get("insufficient_evidence"), found=info.get("found")):
                self.assertEqual(to_ui_payload(rag, retrieved, plain, 1234.56, info, AskConfig()),
                                 self.nb["_to_ui_payload"](rag, retrieved, plain, 1234.56, info))

    def test_html_same_as_notebook(self):
        self.assertEqual(load_index_html(), self.nb["HTML"])


class FakeService:
    def __init__(self, fail=None):
        self.fail = fail
        self.calls = []

    def answer(self, text, compare=False, on_progress=None):
        self.calls.append((text, compare))
        on_progress(2, "처리 시작")
        on_progress(45, None)
        if self.fail:
            raise self.fail
        return AnswerResult(rag=RAG, retrieved=RETRIEVED, plain=None, info=INFO, elapsed_ms=10.0,
                            verdict={"verdict": "TRUE"})


class JobManagerTest(unittest.TestCase):
    def run_jobs(self, service, *questions):
        jobs = JobManager(service, AskConfig())
        ids = [jobs.submit(q, compare=True) for q in questions]
        queued = [dict(jobs.status(i)) for i in ids]
        jobs.stop()
        jobs.run_worker()     # 큐를 모두 처리하고 종료 신호에서 끝난다
        return jobs, ids, queued

    def test_job_done_with_payload_and_verdict(self):
        service = FakeService()
        jobs, ids, queued = self.run_jobs(service, "질문")
        self.assertEqual(queued[0], {"status": "queued", "percent": 0, "stage": "대기 중", "error": None, "result": None})
        status = jobs.status(ids[0])
        self.assertEqual((status["status"], status["percent"], status["stage"]), ("done", 100, "완료"))
        self.assertEqual(status["result"]["claim_verdict"], {"verdict": "TRUE"})
        self.assertEqual(status["result"]["total_ms"], 10.0)
        self.assertEqual(service.calls, [("질문", True)])

    def test_job_error_reports_stage(self):
        with mock.patch("traceback.print_exc"):
            jobs, ids, _ = self.run_jobs(FakeService(fail=RuntimeError("검색 실패")), "질문")
        status = jobs.status(ids[0])
        self.assertEqual(status["status"], "error")
        self.assertEqual(status["error"], "[처리 시작] RuntimeError: 검색 실패")

    def test_unknown_job_is_none(self):
        self.assertIsNone(JobManager(FakeService()).status("없음"))

    def test_old_jobs_are_dropped(self):
        jobs = JobManager(FakeService())
        ids = [jobs.submit(f"q{i}") for i in range(102)]
        self.assertIsNone(jobs.status(ids[0]))
        self.assertIsNotNone(jobs.status(ids[-1]))


@unittest.skipUnless(HAS_FASTAPI, "fastapi 없음 (Colab에서 실행)")
class RoutesTest(unittest.TestCase):
    def test_routes(self):
        from fastapi.testclient import TestClient
        from verifive.api import create_app
        jobs = mock.Mock()
        jobs.submit.return_value = "job1"
        jobs.status.side_effect = lambda i: {"status": "queued"} if i == "job1" else None
        client = TestClient(create_app(jobs, AskConfig(max_question_chars=10), html="<p>ok</p>"))
        self.assertEqual(client.get("/").text, "<p>ok</p>")
        self.assertEqual(client.post("/api/ask", json={"question": "  질문  하나 ", "compare": True}).json(), {"job_id": "job1"})
        jobs.submit.assert_called_once_with("질문 하나", True)
        self.assertEqual(client.post("/api/ask", json={"question": "  "}).status_code, 400)
        self.assertEqual(client.post("/api/ask", json={"question": "가" * 11}).status_code, 400)
        self.assertEqual(client.get("/api/ask/status/job1").json(), {"status": "queued"})
        self.assertEqual(client.get("/api/ask/status/없음").status_code, 404)


class BuildServicesTest(unittest.TestCase):
    """조립 파일이 객체를 올바르게 연결하는지 가짜 모델·DB로 확인한다 (GPU·DB·fastapi 없이)."""

    def test_build_services_wires_everything(self):
        from verifive import app
        from verifive.search import VectorSearchManager
        db = FakeDatabase(results=[(4,), (3,)])
        env = {"DB_HOST": "h", "DB_NAME": "n", "DB_SERVICE_USER": "s", "DB_SERVICE_PASSWORD": "p"}
        loaded = []
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(app, "configure_runtime"), \
             mock.patch.object(app.DatabaseConnectionManager, "from_settings", return_value=db), \
             mock.patch.object(app.RAGGenerator, "load", lambda self: loaded.append(True)), \
             mock.patch.object(app, "create_model", FakeEmbeddingModel), \
             mock.patch.object(app, "create_app", lambda jobs, config: ("web", jobs, config)):
            services = app.build_services()
        self.assertEqual(loaded, [True])                        # 생성기 사전 적재
        self.assertEqual(services.registry.ids(), (4, 3))       # 설정 ID 확인됨
        self.assertIsInstance(services.searcher, VectorSearchManager)
        self.assertIs(services.web_app[1], services.jobs)
        self.assertIsInstance(services.jobs, JobManager)

    def test_check_configs_false_skips_db(self):
        from verifive import app
        db = FakeDatabase()
        env = {"DB_HOST": "h", "DB_NAME": "n", "DB_SERVICE_USER": "s", "DB_SERVICE_PASSWORD": "p"}
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(app, "configure_runtime"), \
             mock.patch.object(app.DatabaseConnectionManager, "from_settings", return_value=db), \
             mock.patch.object(app.RAGGenerator, "load", lambda self: None), \
             mock.patch.object(app, "create_model", FakeEmbeddingModel), \
             mock.patch.object(app, "create_app", lambda jobs, config: None):
            services = app.build_services(check_configs=False)
        self.assertEqual(db.connect_count, 0)
        with self.assertRaises(ValueError):
            services.registry.ids()


if __name__ == "__main__":
    unittest.main()
