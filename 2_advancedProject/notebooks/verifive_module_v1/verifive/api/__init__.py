"""표현 계층: FastAPI 라우트, 작업 큐, UI 응답 변환.

응용 계층(pipeline)의 AnswerService만 사용한다. 검색기·생성기·DB를 직접 부르지 않는다.
"""
from .jobs import JobManager
from .payload import to_ui_payload
from .routes import create_app, load_index_html

__all__ = ["JobManager", "create_app", "load_index_html", "to_ui_payload"]
