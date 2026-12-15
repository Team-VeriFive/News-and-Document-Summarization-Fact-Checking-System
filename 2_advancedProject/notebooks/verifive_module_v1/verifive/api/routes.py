"""FastAPI 라우트. 노트북 cell 23의 AskInput, index(), all_errors(), ask(), ask_status().

※ 이 파일에는 `from __future__ import annotations`를 쓰지 않는다. 쓰면 함수 안에서 정의한 AskInput을
  FastAPI가 문자열 타입 힌트로만 보게 되어 요청 본문을 해석하지 못한다.
"""
import traceback
from importlib import resources

from ..settings import AskConfig


def load_index_html():
    """UI 화면(static/index.html)을 읽는다."""
    return resources.files(__package__).joinpath("static/index.html").read_text(encoding="utf-8")


def create_app(jobs, config=None, html=None):
    """FastAPI 앱을 만든다.

    jobs: JobManager (submit, status)
    config: AskConfig (max_question_chars)
    html: 메인 화면 HTML. 생략하면 static/index.html
    """
    # 웹 서버 패키지는 앱을 만들 때만 불러온다 (서버 없는 환경에서도 패키지 import 가능)
    from fastapi import FastAPI, HTTPException
    from fastapi.responses import HTMLResponse, JSONResponse
    from pydantic import BaseModel

    config = config if config is not None else AskConfig()
    html = html if html is not None else load_index_html()

    class AskInput(BaseModel):
        question: str
        compare: bool = False      # True면 근거 없는 일반 LLM 답변도 함께 생성

    app = FastAPI()

    @app.get("/", response_class=HTMLResponse)
    def index():
        """메인 화면."""
        return html

    @app.exception_handler(Exception)
    async def all_errors(request, exc):
        """처리되지 않은 모든 예외를 콘솔에 출력하고, 500 + 오류 내용을 JSON으로 반환."""
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"detail": f"{type(exc).__name__}: {exc}"})

    @app.post("/api/ask")
    def ask(body: AskInput):
        """질문을 받아 작업 큐에 넣고 job_id를 즉시 반환한다. (실제 처리는 백그라운드 워커)"""
        question = " ".join((body.question or "").split())   # 공백 정리
        if not question:
            raise HTTPException(status_code=400, detail="내용을 입력해주세요.")
        if len(question) > config.max_question_chars:
            raise HTTPException(status_code=400, detail=f"{config.max_question_chars:,}자 이내로 입력해주세요.")
        return {"job_id": jobs.submit(question, body.compare)}

    @app.get("/api/ask/status/{job_id}")
    def ask_status(job_id: str):
        """프론트엔드가 폴링하는 진행 상태 조회. 완료되면 result에 최종 결과가 들어 있다."""
        job = jobs.status(job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
        return job

    return app
