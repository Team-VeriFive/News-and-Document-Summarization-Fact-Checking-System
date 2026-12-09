"""Colab에서 원본 서비스 노트북과 2-2 통합본을 순서대로 실행한다."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from .notebook_integration import SERVICE_CELL_MARKER, integrate_service_notebook


NOTEBOOK_RELATIVE_PATH = Path(
    "2_advancedProject/notebooks/진짜_최종_제출(서비스배포용).ipynb"
)


def run_service_notebook(repo_root: str | Path, ipython: Any = None) -> None:
    """원본 파일을 저장하지 않고 각 코드 셀을 현재 Colab 커널에서 실행한다.

    서비스 셀은 평소처럼 실행 중인 상태로 유지된다. 사용자가 중지하면 그 셀에서
    정리한 뒤 실행을 끝낼 수 있도록 아래의 임시 ngrok 설정 셀은 실행하지 않는다.
    """
    root = Path(repo_root).resolve()
    notebook_path = root / NOTEBOOK_RELATIVE_PATH
    if not notebook_path.is_file():
        raise FileNotFoundError(f"서비스 노트북이 없습니다: {notebook_path}")

    os.environ["VERIFIVE_REPO_ROOT"] = str(root)
    if ipython is None:
        from IPython import get_ipython
        ipython = get_ipython()
    if ipython is None:
        raise RuntimeError("이 실행기는 Colab/IPython 커널에서 실행해야 합니다")

    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    integrated = integrate_service_notebook(notebook)
    print(f"원본 보존형 2-2 통합 실행: {notebook_path.name}")

    for index, cell in enumerate(integrated.get("cells", [])):
        if cell.get("cell_type") != "code":
            continue
        source = "".join(cell.get("source", []))
        if not source.strip():
            continue
        print(f"\n===== CELL {index} 실행 =====", flush=True)
        result = ipython.run_cell(source)
        error = getattr(result, "error_before_exec", None) or getattr(
            result, "error_in_exec", None
        )
        if error is not None:
            raise RuntimeError(f"CELL {index} 실행 실패: {error}") from error
        if SERVICE_CELL_MARKER in source:
            print("2-2 통합 서비스가 종료됐습니다.")
            break
