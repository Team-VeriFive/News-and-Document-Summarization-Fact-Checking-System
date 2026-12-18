import ast
import copy
import json
import os
import sys
import traceback
import unittest
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import patch

from followup.colab_service_runner import (
    COLAB_SECRET_NAMES,
    NOTEBOOK_RELATIVE_PATH,
    _configure_gpu_memory,
    _preload_colab_secrets,
    run_service_notebook,
)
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
        self.assertIn('SearchDBReranker(', source)
        self.assertIn('ServiceMonitor(', source)
        self.assertIn("importlib.reload(monitoring.store)", source)
        self.assertIn("importlib.reload(monitoring)", source)
        self.assertIn("importlib.reload(reranking.reranker)", source)
        self.assertIn("importlib.reload(reranking)", source)
        self.assertIn("service_monitor.register_routes(", source)
        self.assertIn("guarded_search_plan(", source)
        self.assertIn("QUERY_LANGUAGE_PROMPT", source)
        self.assertIn("ANSWER_COMPLETENESS_PROMPT", source)
        self.assertIn("_QUERY_GEN_SYSTEM_PROMPT += QUERY_LANGUAGE_PROMPT", source)
        self.assertIn("SYSTEM_PROMPT += ANSWER_COMPLETENESS_PROMPT", source)
        self.assertNotIn('\nngrok.set_auth_token(userdata.get("NGROK_TOKEN"))', source)
        self.assertIn('conf.get_default().auth_token = os.getenv("NGROK_TOKEN")', source)
        self.assertNotIn(INTEGRATION_MARKER, "".join(service_cell(self.notebook)["source"]))
        self.assertIn("importlib.reload(followup.conversation_job)", source)
        self.assertIn("importlib.reload(followup.answer_quality)", source)
        self.assertLess(
            source.index("importlib.reload(followup.conversation_job)"),
            source.index("from followup import ("),
        )

    def test_model_memory_profile_is_runtime_configurable(self):
        integrated = integrate_service_notebook(self.notebook)
        model_cell = next(
            cell for cell in integrated["cells"]
            if cell.get("cell_type") == "code"
            and "class RAGGenerator:" in "".join(cell.get("source", []))
        )
        source = "".join(model_cell["source"])
        compile(source, "<integrated-model>", "exec")
        self.assertIn('os.environ.get("VERIFIVE_GPU_MEMORY_UTILIZATION", "0.65")', source)
        self.assertNotIn("gpu_memory_utilization=0.65,", source)
        original = json.dumps(self.notebook, ensure_ascii=False)
        self.assertIn("gpu_memory_utilization=0.65,", original)
        self.assertNotIn("VERIFIVE_GPU_MEMORY_UTILIZATION", original)

    def test_gpu_memory_profile_matches_t4_and_preserves_override(self):
        for total_memory, expected in ((16 * 1024**3, "0.85"), (24 * 1024**3, "0.65")):
            with self.subTest(total_memory=total_memory):
                fake_torch = SimpleNamespace(cuda=SimpleNamespace(
                    is_available=lambda: True,
                    get_device_properties=lambda _: SimpleNamespace(total_memory=total_memory),
                ))
                with patch.dict(sys.modules, {"torch": fake_torch}), patch.dict(os.environ, {}, clear=False):
                    os.environ.pop("VERIFIVE_GPU_MEMORY_UTILIZATION", None)
                    _configure_gpu_memory()
                    self.assertEqual(os.environ["VERIFIVE_GPU_MEMORY_UTILIZATION"], expected)
                    os.environ["VERIFIVE_GPU_MEMORY_UTILIZATION"] = "0.91"
                    _configure_gpu_memory()
                    self.assertEqual(os.environ["VERIFIVE_GPU_MEMORY_UTILIZATION"], "0.91")

    def test_pipeline_reuses_known_article_ids_within_one_question(self):
        pipeline_cell = next(
            cell for cell in self.notebook["cells"]
            if cell.get("cell_type") == "code"
            and "class EvidencePipeline:" in "".join(cell.get("source", []))
        )
        tree = ast.parse("".join(pipeline_cell["source"]))
        selected = [
            node for node in tree.body
            if isinstance(node, ast.ClassDef)
            and node.name in {"IngestResult", "EvidencePipeline"}
        ]
        namespace = {
            "dataclass": dataclass,
            "field": field,
            "ProgressFn": Any,
            "_noop": lambda *args: None,
            "traceback": traceback,
            "apply_cleaners": lambda articles, cleaners: articles,
            "article_key": lambda article: article.url,
        }
        exec(compile(ast.Module(body=selected, type_ignores=[]), "<pipeline>", "exec"), namespace)

        class Repository:
            def __init__(self):
                self.calls = 0

            def known_article_ids(self):
                self.calls += 1
                return {"https://old"}

        collected = SimpleNamespace(
            question={"queries": ["질문"], "keywords": ["질문"]},
            articles=[],
            reused_article_ids={"https://old"},
        )
        repository = Repository()
        pipeline = namespace["EvidencePipeline"](
            source=SimpleNamespace(collect=lambda text, known: collected),
            chunker=SimpleNamespace(),
            embedder=SimpleNamespace(),
            repository=repository,
        )
        result = pipeline.run("질문", "qid")
        self.assertEqual(repository.calls, 1)
        self.assertEqual(result["article_ids"], ["https://old"])

    def test_environment_uses_colab_secrets_instead_of_drive_env(self):
        integrated = integrate_service_notebook(self.notebook)
        environment = next(
            cell for cell in integrated["cells"]
            if cell.get("cell_type") == "code"
            and "# VERIFIVE_COLAB_SECRETS_ENV" in "".join(cell.get("source", []))
        )
        source = "".join(environment["source"])
        self.assertIn("os.environ[_secret_name] = userdata.get(_secret_name)", source)
        self.assertNotIn('drive.mount("/content/drive")', source)
        self.assertNotIn('SECRETS_DIR = "/content/drive/MyDrive/secrets"', source)
        self.assertNotIn("load_dotenv(ENV_PATH", source)
        self.assertNotIn("VERIFIVE_COLAB_SECRETS_ENV", json.dumps(self.notebook, ensure_ascii=False))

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

    def test_colab_secrets_are_preloaded_without_repeated_nested_reads(self):
        calls = []

        def fake_get(name):
            calls.append(name)
            return f"secret-{name}"

        userdata = SimpleNamespace(get=fake_get)
        colab = ModuleType("google.colab")
        colab.userdata = userdata
        google = ModuleType("google")
        google.colab = colab
        modules = {"google": google, "google.colab": colab}
        with patch.dict(sys.modules, modules):
            cached, original_get = _preload_colab_secrets()
            self.assertEqual(calls, list(COLAB_SECRET_NAMES))
            for name in COLAB_SECRET_NAMES:
                self.assertEqual(cached.get(name), f"secret-{name}")
            self.assertEqual(len(calls), len(COLAB_SECRET_NAMES))
            self.assertEqual(cached.get("OTHER"), "secret-OTHER")
            cached.get = original_get

    def test_colab_secret_alias_supports_existing_lowercase_ngrok(self):
        calls = []

        class SecretNotFoundError(Exception):
            pass

        def fake_get(name):
            calls.append(name)
            if name == "NGROK_TOKEN":
                raise SecretNotFoundError(name)
            return f"secret-{name}"

        userdata = SimpleNamespace(get=fake_get)
        colab = ModuleType("google.colab")
        colab.userdata = userdata
        google = ModuleType("google")
        google.colab = colab
        modules = {"google": google, "google.colab": colab}
        with patch.dict(sys.modules, modules):
            cached, original_get = _preload_colab_secrets()
            self.assertEqual(calls[-2:], ["NGROK_TOKEN", "ngrok"])
            self.assertEqual(cached.get("NGROK_TOKEN"), "secret-ngrok")
            cached.get = original_get

    def test_colab_secret_read_retries_once_after_permission_timeout(self):
        calls = []

        class SecretNotFoundError(Exception):
            pass

        def fake_get(name):
            calls.append(name)
            if name == "NGROK_TOKEN" or (name == "ngrok" and calls.count("ngrok") == 1):
                raise SecretNotFoundError(name)
            return f"secret-{name}"

        userdata = SimpleNamespace(get=fake_get)
        colab = ModuleType("google.colab")
        colab.userdata = userdata
        google = ModuleType("google")
        google.colab = colab
        modules = {"google": google, "google.colab": colab}
        with patch.dict(sys.modules, modules):
            cached, original_get = _preload_colab_secrets()
            self.assertEqual(calls[-3:], ["NGROK_TOKEN", "ngrok", "ngrok"])
            self.assertEqual(cached.get("NGROK_TOKEN"), "secret-ngrok")
            cached.get = original_get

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
