"""Colab에서 원본 검색 셀만 골라 가벼운 재정렬 평가 환경을 만든다."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


NOTEBOOK_RELATIVE_PATH = Path(
    "2_advancedProject/notebooks/진짜_최종_제출(서비스배포용).ipynb"
)

# Qwen/vLLM, UI, ngrok 없이 search()에 필요한 원본 셀만 선택한다.
REQUIRED_CELL_MARKERS = (
    "class DatabaseConnectionManager",
    "DATABASE = DatabaseConnectionManager(",
    "# CELL 10. 청킹 임베딩 모델 생성",
    "# CELL 15. VectorSearchManager",
)

BOOTSTRAP_SOURCE = """\
import os
import numpy as np
import psycopg
from dotenv import load_dotenv
from google.colab import userdata
from psycopg.rows import dict_row
from sentence_transformers import SentenceTransformer
from zoneinfo import ZoneInfo

for _secret_name in ("DB_HOST", "DB_NAME", "DB_SERVICE_USER", "DB_SERVICE_PASSWORD"):
    if not os.getenv(_secret_name):
        os.environ[_secret_name] = userdata.get(_secret_name)
"""

FINAL_SOURCE = """\
model = create_model()
vector_search_manager = VectorSearchManager(model)

def list_searchable_article_ids():
    with DATABASE.connect() as conn, conn.cursor() as cur:
        cur.execute(\"\"\"
            SELECT DISTINCT a.url
            FROM news.articles a
            JOIN news.chunks c ON c.article_id = a.article_id
            JOIN news.embeddings e ON e.chunk_id = c.chunk_id
        \"\"\")
        return {row[0] for row in cur.fetchall()}
"""


def _run_cell(ipython: Any, source: str, label: str) -> None:
    result = ipython.run_cell(source)
    error = getattr(result, "error_before_exec", None) or getattr(
        result, "error_in_exec", None
    )
    if error is not None:
        raise RuntimeError(f"{label} 실행 실패: {error}") from error


def initialize_search_backend(repo_root: str | Path, ipython: Any = None) -> tuple[Any, Any]:
    """원본 ``VectorSearchManager.search``와 DB 기사 조회 함수를 반환한다.

    원본 노트북 파일은 수정하지 않으며 서버·생성 모델·수집 코드는 실행하지 않는다.
    """
    root = Path(repo_root).resolve()
    notebook_path = root / NOTEBOOK_RELATIVE_PATH
    if not notebook_path.is_file():
        raise FileNotFoundError(f"서비스 노트북이 없습니다: {notebook_path}")
    if ipython is None:
        from IPython import get_ipython
        ipython = get_ipython()
    if ipython is None:
        raise RuntimeError("이 실행기는 Colab/IPython 커널에서 실행해야 합니다.")

    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    code_sources = [
        "".join(cell.get("source", []))
        for cell in notebook.get("cells", [])
        if cell.get("cell_type") == "code"
    ]
    selected: list[str] = []
    for marker in REQUIRED_CELL_MARKERS:
        matches = [source for source in code_sources if marker in source]
        if len(matches) != 1:
            raise RuntimeError(f"원본 검색 셀 식별 실패({len(matches)}건): {marker}")
        selected.append(matches[0])

    _run_cell(ipython, BOOTSTRAP_SOURCE, "검색 평가 import")
    for index, source in enumerate(selected, 1):
        _run_cell(ipython, source, f"원본 검색 셀 {index}")
    _run_cell(ipython, FINAL_SOURCE, "검색 모델 초기화")

    namespace = ipython.user_ns
    return namespace["vector_search_manager"], namespace["list_searchable_article_ids"]
