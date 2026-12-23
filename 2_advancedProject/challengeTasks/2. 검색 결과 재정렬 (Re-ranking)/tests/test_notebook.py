from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path


TASK_ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK_PATH = TASK_ROOT / "VeriFive_도전2_재정렬평가.ipynb"


class NotebookTests(unittest.TestCase):
    def test_notebook_is_valid_and_has_no_saved_outputs(self):
        notebook = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))
        self.assertEqual(notebook["nbformat"], 4)
        code_cells = [cell for cell in notebook["cells"] if cell["cell_type"] == "code"]
        self.assertEqual(len(code_cells), 1)
        self.assertEqual(code_cells[0]["outputs"], [])
        source = "".join(code_cells[0]["source"])
        self.assertIn("VERIFIVE_REPO_URL", source)
        self.assertIn('"VERIFIVE_REF", "main"', source)
        self.assertIn('Team-VeriFive/News-and-Document-Summarization-Fact-Checking-System.git', source)
        self.assertIn('"L4" not in torch.cuda.get_device_name(0).upper()', source)
        self.assertIn("vector_search_manager.search,", source)
        self.assertIn('"results" / "colab_l4_261223"', source)
        self.assertIn('paths["effectiveness"].read_text', source)
        self.assertIn("candidate_k=100", source)
        self.assertIn("available_article_ids=available_article_ids", source)
        self.assertIn("save_evaluation_results", source)
        self.assertIn("importlib.reload(reranking.colab_runner)", source)
        self.assertIn("importlib.reload(reranking.evaluation)", source)
        self.assertIn("importlib.reload(reranking.reranker)", source)

    def test_bootstrap_python_is_syntactically_valid(self):
        notebook = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))
        source = "".join(notebook["cells"][1]["source"])
        python_source = "\n".join(
            line for line in source.splitlines() if not line.lstrip().startswith("%")
        )
        ast.parse(python_source)


if __name__ == "__main__":
    unittest.main()
