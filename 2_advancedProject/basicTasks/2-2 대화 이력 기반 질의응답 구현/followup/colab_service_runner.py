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

COLAB_SECRET_NAMES = (
    "DB_HOST",
    "DB_NAME",
    "DB_SERVICE_USER",
    "DB_SERVICE_PASSWORD",
    "NAVER_CLIENT_ID",
    "NAVER_CLIENT_SECRET",
    "NGROK_TOKEN",
)
COLAB_SECRET_ALIASES = {
    "NGROK_TOKEN": ("NGROK_TOKEN", "ngrok"),
}


def _preload_colab_secrets():
    """중첩 셀의 secret 시간 초과를 막기 위해 값을 Colab 안에서만 캐시한다."""
    try:
        from google.colab import userdata
    except ImportError:
        return None, None

    values = {}
    for name in COLAB_SECRET_NAMES:
        aliases = COLAB_SECRET_ALIASES.get(name, (name,))
        for index, alias in enumerate(aliases):
            is_last_alias = index == len(aliases) - 1
            # 첫 권한 승인 직후 Colab이 시간 초과를 반환해도 한 번 더 읽으면
            # 승인된 값을 바로 가져올 수 있으므로 셀 전체를 다시 실행할 필요가 없게 한다.
            for attempt in range(2 if is_last_alias else 1):
                try:
                    values[name] = userdata.get(alias)
                    break
                except Exception as exc:
                    if type(exc).__name__ != "SecretNotFoundError":
                        raise
                    if not is_last_alias:
                        break
                    if attempt == 1:
                        raise
            if name in values:
                break
    original_get = userdata.get

    def cached_get(key):
        if key in values:
            return values[key]
        return original_get(key)

    userdata.get = cached_get
    return userdata, original_get


def _configure_gpu_memory() -> None:
    """16 GB급 GPU에서는 14B AWQ 모델과 KV 캐시가 함께 적재되도록 조정한다."""
    try:
        import torch
        if not torch.cuda.is_available():
            return
        total_memory = torch.cuda.get_device_properties(0).total_memory
    except (ImportError, RuntimeError):
        return
    profile = "0.85" if total_memory <= 20 * 1024**3 else "0.65"
    os.environ.setdefault("VERIFIVE_GPU_MEMORY_UTILIZATION", profile)


def run_service_notebook(repo_root: str | Path, ipython: Any = None) -> None:
    """원본 파일을 저장하지 않고 각 코드 셀을 현재 Colab 커널에서 실행한다.

    서비스 셀은 평소처럼 실행 중인 상태로 유지된다. 사용자가 중지하면 그 셀에서
    정리한 뒤 실행을 끝낸 뒤 아래의 임시 ngrok 설정 셀은 실행하지 않는다.
    """
    root = Path(repo_root).resolve()
    notebook_path = root / NOTEBOOK_RELATIVE_PATH
    if not notebook_path.is_file():
        raise FileNotFoundError(f"서비스 노트북이 없습니다: {notebook_path}")

    os.environ["VERIFIVE_REPO_ROOT"] = str(root)
    _configure_gpu_memory()
    if ipython is None:
        from IPython import get_ipython
        ipython = get_ipython()
    if ipython is None:
        raise RuntimeError("이 실행기는 Colab/IPython 커널에서 실행해야 합니다")

    notebook = json.loads(notebook_path.read_text(encoding="utf-8"))
    integrated = integrate_service_notebook(notebook)
    print(f"원본 보존형 2-2 통합 실행: {notebook_path.name}")

    userdata, original_get = _preload_colab_secrets()
    try:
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
    finally:
        if userdata is not None:
            userdata.get = original_get
