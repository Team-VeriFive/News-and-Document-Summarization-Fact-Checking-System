from __future__ import annotations

import ast
import json
import unicodedata
import unittest
from pathlib import Path

from reranking.evaluation import load_eval_set


TASK_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = TASK_ROOT.parents[2]
SOURCE_NOTEBOOK = REPO_ROOT / (
    "1_basicProject/challengeTasks/3. 검색 성능 정량 평가/"
    "기본_3_도전_검색_성능_정량_평가(코드).ipynb"
)


class EvalSetSourceTests(unittest.TestCase):
    def test_csv_exactly_matches_original_team_eval_set(self):
        notebook = json.loads(SOURCE_NOTEBOOK.read_text(encoding="utf-8"))
        source = "".join(notebook["cells"][1]["source"])
        tree = ast.parse(source)
        assignment = next(
            node for node in tree.body
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "EVAL_SET" for target in node.targets)
        )
        expected = []
        for item in assignment.value.elts:
            question = ast.literal_eval(item.elts[0])
            urls = [
                "https://n.news.naver.com/article/" + ast.literal_eval(call.args[0])
                for call in item.elts[1].elts
            ]
            expected.append((question, tuple(urls)))

        actual = [(case.question, case.gold_article_ids) for case in load_eval_set(TASK_ROOT / "eval_set.csv")]
        normalize = lambda rows: [
            (unicodedata.normalize("NFC", question), golds)
            for question, golds in rows
        ]
        self.assertEqual(normalize(actual), normalize(expected))


if __name__ == "__main__":
    unittest.main()
