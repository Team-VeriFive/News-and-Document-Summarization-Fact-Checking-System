"""원본 노트북의 셀 코드를 꺼내 실행하는 도우미. 모듈과 노트북의 결과가 같은지 비교할 때 쓴다.

원본: verifive_module_v1/../진짜_최종_제출(서비스배포용).ipynb
"""
import json
from pathlib import Path

NOTEBOOK_PATH = Path(__file__).resolve().parents[2] / "진짜_최종_제출(서비스배포용).ipynb"


def cell_source(header):
    """첫 줄이 header로 시작하는 코드 셀의 소스. (예: "# CELL 6.")"""
    cells = json.loads(NOTEBOOK_PATH.read_text(encoding="utf-8"))["cells"]
    for cell in cells:
        src = "".join(cell["source"])
        if cell["cell_type"] == "code" and src.lstrip().startswith(header):
            # 노트북 전용 명령(%pip, !rm 등)은 파이썬으로 실행할 수 없으므로 뺀다
            return "\n".join(line for line in src.splitlines() if not line.lstrip().startswith(("%", "!")))
    raise LookupError(f"노트북에서 셀을 찾지 못했습니다: {header}")


def run_cells(namespace, *headers):
    """주어진 셀들을 namespace(dict)에서 차례로 실행하고 namespace를 돌려준다."""
    for header in headers:
        exec(compile(cell_source(header), f"<notebook {header}>", "exec"), namespace)
    return namespace


def available():
    return NOTEBOOK_PATH.exists()
