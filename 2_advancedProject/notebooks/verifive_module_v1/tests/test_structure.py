"""계층 규칙 검사: 각 모듈의 import 문을 읽어 아키텍처 문서 3장의 의존 방향을 지키는지 확인한다.

모듈을 실제로 import하지 않고 소스만 읽으므로 GPU·DB·외부 패키지 없이 실행된다.
"""
import ast
import unittest
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parents[1] / "verifive"

CORE = {"settings", "domain", "interfaces"}

# 계층 이름 → import해도 되는 verifive 안의 계층 이름
ALLOWED = {
    "settings": set(),
    "domain": set(),
    "interfaces": {"domain"},
    "db": CORE,
    "collect": CORE,
    "indexing": CORE,
    "search": CORE | {"db"},
    "rag": CORE,
    "pipeline": CORE,
    "api": CORE | {"pipeline"},
    "app": None,  # 조립 파일은 모든 계층을 import할 수 있다
}


def _layer_of(path):
    """verifive/ 아래 파일 경로 → 계층 이름 (첫 번째 폴더 또는 파일 이름)."""
    rel = path.relative_to(PACKAGE_DIR)
    return rel.parts[0] if len(rel.parts) > 1 else rel.stem


def _imported_layers(path):
    """파일 안에서 import하는 verifive 계층 이름 집합 (상대 import 포함)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    rel_parts = list(path.relative_to(PACKAGE_DIR).with_suffix("").parts)
    layers = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                parts = alias.name.split(".")
                if parts[0] == "verifive" and len(parts) > 1:
                    layers.add(parts[1])
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0:
                parts = (node.module or "").split(".")
                if parts[0] != "verifive":
                    continue
                parts = parts[1:]
            else:
                # 상대 import: 현재 모듈이 속한 패키지에서 (level - 1)만큼 올라간 뒤 module을 붙인다
                package = rel_parts[:-1]   # a/b.py → [a], a/__init__.py → [a], settings.py → []
                base = package[:len(package) - (node.level - 1)]
                parts = base + (node.module.split(".") if node.module else [])
            if parts:
                layers.add(parts[0])
            else:
                # "from . import x" 형태로 패키지 최상위를 가리키면 가져온 이름이 곧 계층
                layers.update(alias.name for alias in node.names)
    return layers


class LayerRuleTest(unittest.TestCase):
    def test_package_exists(self):
        self.assertTrue((PACKAGE_DIR / "__init__.py").exists())

    def test_every_file_belongs_to_known_layer(self):
        for path in PACKAGE_DIR.rglob("*.py"):
            if path == PACKAGE_DIR / "__init__.py":
                continue
            with self.subTest(file=str(path.relative_to(PACKAGE_DIR))):
                self.assertIn(_layer_of(path), ALLOWED)

    def test_imports_follow_layer_rules(self):
        for path in PACKAGE_DIR.rglob("*.py"):
            if path == PACKAGE_DIR / "__init__.py":
                continue
            layer = _layer_of(path)
            allowed = ALLOWED.get(layer)
            if allowed is None:
                continue
            used = _imported_layers(path) - {layer}
            with self.subTest(file=str(path.relative_to(PACKAGE_DIR))):
                self.assertFalse(used - allowed, f"{layer} 계층이 허용되지 않은 계층을 import: {sorted(used - allowed)}")


if __name__ == "__main__":
    unittest.main()
