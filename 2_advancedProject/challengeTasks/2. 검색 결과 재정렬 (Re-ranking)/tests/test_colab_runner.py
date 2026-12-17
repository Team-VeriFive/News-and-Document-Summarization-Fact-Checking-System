from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from reranking.colab_runner import (
    BOOTSTRAP_SOURCE,
    FINAL_SOURCE,
    REQUIRED_CELL_MARKERS,
    initialize_search_backend,
)


TASK_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = TASK_ROOT.parents[2]


class FakeResult:
    error_before_exec = None
    error_in_exec = None


class FakeIPython:
    def __init__(self):
        self.sources = []
        self.user_ns = {}

    def run_cell(self, source):
        self.sources.append(source)
        if source == FINAL_SOURCE:
            self.user_ns["vector_search_manager"] = object()
            self.user_ns["list_searchable_article_ids"] = lambda: {"a"}
        return FakeResult()


class ColabRunnerTests(unittest.TestCase):
    def test_only_original_search_cells_are_executed(self):
        ipython = FakeIPython()
        manager, article_loader = initialize_search_backend(REPO_ROOT, ipython)
        self.assertIs(manager, ipython.user_ns["vector_search_manager"])
        self.assertEqual(article_loader(), {"a"})
        self.assertEqual(len(ipython.sources), len(REQUIRED_CELL_MARKERS) + 2)
        joined = "\n".join(ipython.sources)
        for marker in REQUIRED_CELL_MARKERS:
            self.assertIn(marker, joined)
        self.assertNotIn("generator._load()", joined)
        self.assertNotIn("ngrok.connect", joined)
        self.assertNotIn("# cell 23. UI 구현부", joined)

    def test_bootstrap_loads_neon_secrets_into_environment(self):
        for name in ("DB_HOST", "DB_NAME", "DB_SERVICE_USER", "DB_SERVICE_PASSWORD"):
            self.assertIn(f'"{name}"', BOOTSTRAP_SOURCE)
        self.assertIn("os.environ[_secret_name] = userdata.get(_secret_name)", BOOTSTRAP_SOURCE)
        self.assertNotIn("print(", BOOTSTRAP_SOURCE)

    def test_missing_service_notebook_fails_clearly(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(FileNotFoundError):
                initialize_search_backend(directory, FakeIPython())


if __name__ == "__main__":
    unittest.main()
