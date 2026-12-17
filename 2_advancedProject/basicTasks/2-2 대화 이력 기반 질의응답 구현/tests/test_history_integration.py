import ast
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path

from followup.colab_service_runner import NOTEBOOK_RELATIVE_PATH
from followup.notebook_integration import SERVICE_CELL_MARKER, integrate_service_notebook


TASK_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = TASK_ROOT.parents[2]
NOTEBOOK_PATH = REPO_ROOT / NOTEBOOK_RELATIVE_PATH


def load_service_source(integrated=False):
    notebook = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))
    if integrated:
        notebook = integrate_service_notebook(notebook)
    cell = next(
        cell for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
        and SERVICE_CELL_MARKER in "".join(cell.get("source", []))
    )
    return "".join(cell["source"])


def load_history_functions(database):
    tree = ast.parse(load_service_source())
    names = {"save_answer", "list_history", "get_history_item"}
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    namespace = {"DATABASE": database, "Jsonb": lambda value: value}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<history-functions>", "exec"), namespace)
    return namespace


class FakeCursor:
    def __init__(self, database):
        self.database = database
        self.rows = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, query, params):
        self.database.calls.append((query, params))
        normalized = " ".join(query.split())
        if normalized.startswith("SELECT public_id"):
            self.rows = [(
                "018f2f3c-1234-7abc-8def-0123456789ab",
                "저장된 질문",
                "TRUE",
                datetime(2026, 12, 16, 6, 18, 51, tzinfo=timezone.utc),
            )]
        elif normalized.startswith("SELECT question_text, answer_json"):
            self.rows = [("저장된 질문", {"answer": "저장된 답변", "sources": []})]
        else:
            self.rows = []

    def fetchall(self):
        return self.rows

    def fetchone(self):
        return self.rows[0] if self.rows else None


class FakeConnection:
    def __init__(self, database):
        self.database = database

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def cursor(self):
        return FakeCursor(self.database)


class FakeDatabase:
    def __init__(self):
        self.calls = []

    def connect(self):
        return FakeConnection(self)


class HistoryIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.database = FakeDatabase()
        self.functions = load_history_functions(self.database)

    def test_save_answer_stores_original_question_full_result_and_verdict(self):
        result = {"answer": "저장된 답변", "sources": [], "claim_verdict": {"verdict": "TRUE"}}
        self.functions["save_answer"]("원문 후속 질문", result)
        query, params = self.database.calls[0]
        self.assertIn("INSERT INTO evaluation.questions", query)
        self.assertEqual(params, ("원문 후속 질문", result, "TRUE"))

    def test_list_history_returns_only_saved_answers_with_uuid_timestamp(self):
        items = self.functions["list_history"]()
        query, params = self.database.calls[0]
        self.assertIn("WHERE answer_json IS NOT NULL", query)
        self.assertIn("ORDER BY public_id DESC", query)
        self.assertIn("uuid_extract_timestamp(public_id)", query)
        self.assertEqual(params, (50,))
        self.assertEqual(items[0]["question"], "저장된 질문")
        self.assertEqual(items[0]["created_at"], "2026-12-16T06:18:51+00:00")

    def test_get_history_item_returns_complete_saved_ui_payload(self):
        item = self.functions["get_history_item"]("018f2f3c-1234-7abc-8def-0123456789ab")
        _, params = self.database.calls[0]
        self.assertEqual(params, ("018f2f3c-1234-7abc-8def-0123456789ab",))
        self.assertEqual(item["result"]["answer"], "저장된 답변")

    def test_pr30_integration_preserves_history_api_and_serves_script(self):
        source = load_service_source(integrated=True)
        self.assertIn("def list_history(limit=50):", source)
        self.assertIn("def get_history_item(public_id):", source)
        self.assertIn('@app.get("/api/history")', source)
        self.assertIn('@app.get("/api/history/{public_id}")', source)
        self.assertIn('@app.get("/history.js")', source)
        self.assertIn('WEB_ROOT / "history.js"', source)


if __name__ == "__main__":
    unittest.main()
