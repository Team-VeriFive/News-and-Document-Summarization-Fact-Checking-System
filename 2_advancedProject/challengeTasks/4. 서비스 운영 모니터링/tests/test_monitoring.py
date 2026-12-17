from __future__ import annotations

import unittest

from monitoring import MetricsStore, NeonMetricsRepository, ServiceMonitor


class MetricsStoreTests(unittest.TestCase):
    def test_summary_counts_latency_errors_and_hides_questions(self):
        store = MetricsStore()
        store.start("a")
        store.finish("a", {
            "total_ms": 100, "generation_ms": 60, "retrieval_ms": 20,
            "source_count": 2, "question": "저장하면 안 되는 원문",
        })
        store.start("b")
        store.fail("b", error_stage="검색", error_type="TimeoutError")
        store.start("active")

        summary = store.summary()

        self.assertEqual(summary["request_count"], 2)
        self.assertEqual(summary["success_count"], 1)
        self.assertEqual(summary["error_count"], 1)
        self.assertEqual(summary["error_rate"], 50.0)
        self.assertEqual(summary["active_count"], 1)
        self.assertEqual(summary["total_ms"]["avg"], 100.0)
        self.assertEqual(summary["generation_ms"]["p50"], 60.0)
        self.assertEqual(summary["retrieval_ms"]["max"], 20.0)
        self.assertEqual(summary["error_types"], {"TimeoutError": 1})
        self.assertNotIn("question", store.recent()[1])
        self.assertNotIn("저장하면 안 되는 원문", str(store.recent()))

    def test_recent_limit_is_validated(self):
        with self.assertRaises(ValueError):
            MetricsStore().recent(0)
        with self.assertRaises(ValueError):
            MetricsStore().recent(201)


class FakeCursor:
    def __init__(self, errors=None):
        self.calls = []
        self.errors = list(errors or [])

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        if self.errors:
            raise self.errors.pop(0)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class FakeConnection:
    def __init__(self, cursor):
        self.cursor_instance = cursor

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return self.cursor_instance


class FakeDatabase:
    def __init__(self, errors=None):
        self.cursor_instance = FakeCursor(errors)

    def connect(self):
        return FakeConnection(self.cursor_instance)


class NeonRepositoryTests(unittest.TestCase):
    def test_existing_table_and_event_are_used_without_ddl_or_question_text(self):
        database = FakeDatabase()
        repository = NeonMetricsRepository(database)
        repository.initialize()
        repository.record({
            "job_id": "a", "status": "done",
            "started_at": "2026-12-16T00:00:00+00:00",
            "finished_at": "2026-12-16T00:00:01+00:00",
            "total_ms": 1000, "generation_ms": 600, "retrieval_ms": 100,
            "model": "qwen", "source_count": 2, "insufficient": False,
            "is_followup": True, "error_stage": None, "error_type": None,
        })

        self.assertTrue(repository.health()["ready"])
        self.assertEqual(len(database.cursor_instance.calls), 2)
        probe_sql, _ = database.cursor_instance.calls[0]
        self.assertIn("SELECT 1 FROM evaluation.service_metrics LIMIT 0", probe_sql)
        insert_sql, params = database.cursor_instance.calls[1]
        self.assertIn("evaluation.service_metrics", insert_sql)
        self.assertNotIn("CREATE", " ".join(sql for sql, _ in database.cursor_instance.calls))
        self.assertNotIn("question", insert_sql.lower())
        self.assertEqual(params[0], "a")

    def test_missing_table_still_initializes_schema(self):
        class UndefinedTable(Exception):
            pass

        database = FakeDatabase([UndefinedTable()])
        repository = NeonMetricsRepository(database)
        repository.initialize()

        self.assertTrue(repository.health()["ready"])
        self.assertEqual(len(database.cursor_instance.calls), 2)
        schema_sql, _ = database.cursor_instance.calls[1]
        self.assertIn("CREATE TABLE IF NOT EXISTS evaluation.service_metrics", schema_sql)

    def test_database_failure_is_visible_and_does_not_raise(self):
        class BrokenDatabase:
            def connect(self):
                raise PermissionError("no create permission")

        repository = NeonMetricsRepository(BrokenDatabase())
        repository.initialize()
        self.assertFalse(repository.health()["ready"])
        self.assertEqual(repository.health()["error_type"], "PermissionError")


class ServiceMonitorTests(unittest.TestCase):
    def test_instrumentation_preserves_job_flow_and_measures_search(self):
        jobs = {"job-1": {}}

        def set_state(job_id, **values):
            jobs[job_id].update(values)

        class SearchManager:
            def search(self, query, **kwargs):
                return [{"text": query}]

        namespace = {
            "jobs": jobs,
            "_set": set_state,
            "vector_search_manager": SearchManager(),
        }
        monitor = ServiceMonitor()
        monitor.instrument(namespace)
        monitor.instrument(namespace)
        replacement = ServiceMonitor(store=monitor.store)
        replacement.instrument(namespace)

        namespace["_set"]("job-1", status="running")
        result = namespace["vector_search_manager"].search("질문")
        namespace["_set"]("job-1", status="done", result={
            "total_ms": 123, "generation_ms": 80, "source_count": 1,
        })

        self.assertEqual(result, [{"text": "질문"}])
        self.assertEqual(jobs["job-1"]["status"], "done")
        self.assertEqual(monitor.summary()["success_count"], 1)
        self.assertIsNotNone(monitor.store.recent()[0]["retrieval_ms"])

    def test_worker_error_is_classified_without_raw_error_storage(self):
        jobs = {"bad": {}}

        def set_state(job_id, **values):
            jobs[job_id].update(values)

        namespace = {"jobs": jobs, "_set": set_state}
        monitor = ServiceMonitor()
        monitor.instrument(namespace)
        namespace["_set"]("bad", status="running")
        namespace["_set"](
            "bad", status="error", stage="실패",
            error="[근거 검색] TimeoutError: host=secret-password",
        )

        event = monitor.store.recent()[0]
        self.assertEqual(event["error_stage"], "근거 검색")
        self.assertEqual(event["error_type"], "TimeoutError")
        self.assertNotIn("secret-password", str(event))


if __name__ == "__main__":
    unittest.main()
