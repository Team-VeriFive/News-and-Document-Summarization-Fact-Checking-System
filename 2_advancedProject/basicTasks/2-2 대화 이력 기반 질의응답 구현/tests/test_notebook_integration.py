import copy
import json
import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from followup.colab_service_runner import NOTEBOOK_RELATIVE_PATH, run_service_notebook
from followup.notebook_integration import (
    INTEGRATION_MARKER,
    SERVICE_CELL_MARKER,
    integrate_service_notebook,
)


TASK_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = TASK_ROOT.parents[2]
NOTEBOOK_PATH = REPO_ROOT / NOTEBOOK_RELATIVE_PATH
BOOTSTRAP_PATH = TASK_ROOT / "VeriFive_2-2_통합실행.ipynb"


def service_cell(notebook):
    return next(
        cell for cell in notebook["cells"]
        if cell.get("cell_type") == "code"
        and SERVICE_CELL_MARKER in "".join(cell.get("source", []))
    )


class NotebookIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.notebook = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))

    def test_integrates_current_notebook_without_mutating_source(self):
        original = copy.deepcopy(self.notebook)
        integrated = integrate_service_notebook(self.notebook)
        self.assertEqual(self.notebook, original)
        source = "".join(service_cell(integrated)["source"])
        compile(source, "<integrated-service>", "exec")
        self.assertIn(INTEGRATION_MARKER, source)
        self.assertIn("session_id: str", source)
        self.assertIn("ConversationJobRunner.from_namespace", source)
        self.assertIn("job_id, text, compare, session_id = task", source)
        self.assertIn('@app.post("/api/conversation/reset")', source)
        self.assertIn('@app.get("/conversation_session.js")', source)
        self.assertIn('HTML = (WEB_ROOT / "index.html").read_text', source)
        self.assertNotIn(INTEGRATION_MARKER, "".join(service_cell(self.notebook)["source"]))

    def test_integration_is_idempotent(self):
        once = integrate_service_notebook(self.notebook)
        twice = integrate_service_notebook(once)
        self.assertEqual(once, twice)

    def test_bootstrap_is_valid_and_contains_no_secret_values(self):
        bootstrap = json.loads(BOOTSTRAP_PATH.read_text(encoding="utf-8"))
        code = "\n".join(
            "".join(cell.get("source", []))
            for cell in bootstrap["cells"] if cell.get("cell_type") == "code"
        )
        compile(code, "<colab-bootstrap>", "exec")
        self.assertIn("run_service_notebook(ROOT)", code)
        self.assertIn("https://github.com/Team-VeriFive/News-and-Document-Summarization-Fact-Checking-System.git", code)
        self.assertIn('os.environ.get("VERIFIVE_REF", "main")', code)
        self.assertNotIn("feature/followup-service-ui-clean", code)
        self.assertNotIn("DB_SERVICE_PASSWORD =", code)
        self.assertNotIn("NGROK_TOKEN =", code)

    def test_colab_runner_executes_integrated_cells_and_stops_after_service(self):
        calls = []

        class FakeIPython:
            def run_cell(self, source):
                calls.append(source)
                return SimpleNamespace(error_before_exec=None, error_in_exec=None)

        with patch.dict(os.environ, {}, clear=False):
            run_service_notebook(REPO_ROOT, ipython=FakeIPython())
            self.assertEqual(os.environ["VERIFIVE_REPO_ROOT"], str(REPO_ROOT.resolve()))

        self.assertTrue(calls)
        self.assertIn(SERVICE_CELL_MARKER, calls[-1])
        self.assertIn(INTEGRATION_MARKER, calls[-1])
        self.assertFalse(any(SERVICE_CELL_MARKER in source for source in calls[:-1]))


if __name__ == "__main__":
    unittest.main()
