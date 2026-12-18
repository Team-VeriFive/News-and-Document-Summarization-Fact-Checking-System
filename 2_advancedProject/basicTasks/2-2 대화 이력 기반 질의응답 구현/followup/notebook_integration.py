"""서비스 노트북을 파일로 덮어쓰지 않고 2-2 실행본으로 변환한다.

Colab 실행기가 원본 ipynb를 읽은 뒤 메모리에서만 서비스 셀을 교체한다.
저장소의 원본 노트북과 팀원의 로컬 사본은 수정하지 않는다.
"""

from __future__ import annotations

import copy
from typing import Any


SERVICE_CELL_MARKER = "# cell 23. UI 구현부"
INTEGRATION_MARKER = "# VERIFIVE_2_2_RUNTIME_INTEGRATION"
ENVIRONMENT_MARKER = 'SECRETS_DIR = "/content/drive/MyDrive/secrets"'
COLAB_ENV_MARKER = "# VERIFIVE_COLAB_SECRETS_ENV"
MODEL_CELL_MARKER = "class RAGGenerator:"
GPU_MEMORY_ENV_MARKER = "VERIFIVE_GPU_MEMORY_UTILIZATION"


def integrate_model_cell(source: str) -> str:
    """실행 환경의 GPU 메모리 설정을 원본 수정 없이 주입한다."""
    if GPU_MEMORY_ENV_MARKER in source:
        return source
    return _replace_once(
        source,
        "gpu_memory_utilization=0.65,    # GPU 메모리의 65%까지만 vLLM이 사용 (나머지는 임베딩 모델 등을 위해 남김)",
        'gpu_memory_utilization=float(os.environ.get("VERIFIVE_GPU_MEMORY_UTILIZATION", "0.65")),  # 실행 GPU에 맞게 실행기가 설정',
        "vLLM GPU 메모리 설정",
    )


def integrate_environment_cell(source: str) -> str:
    """원본의 Drive .env 의존성을 Colab 보안 비밀 주입으로 바꾼다."""
    if COLAB_ENV_MARKER in source:
        return source
    source = _replace_once(
        source,
        'drive.mount("/content/drive")\n',
        '# Colab 보안 비밀을 사용하므로 Drive 마운트는 생략합니다.\n',
        "Drive 마운트 생략",
    )
    old = '''SECRETS_DIR = "/content/drive/MyDrive/secrets"
ENV_PATH = next(
    (os.path.join(SECRETS_DIR, n) for n in [".env", ".env.example"]
     if os.path.isfile(os.path.join(SECRETS_DIR, n))),
    None,
)
if ENV_PATH is None or not load_dotenv(ENV_PATH, override=True):
    raise FileNotFoundError(f"{SECRETS_DIR} 에서 .env 를 읽지 못했습니다. 목록: {os.listdir(SECRETS_DIR)}")
'''
    new = '''# VERIFIVE_COLAB_SECRETS_ENV
# 실행기가 미리 승인·캐시한 Colab 보안 비밀만 환경 변수에 주입합니다.
# 원본 서비스의 MyDrive/secrets/.env 파일은 요구하지 않습니다.
from google.colab import userdata
for _secret_name in (
    "DB_HOST", "DB_NAME", "DB_SERVICE_USER", "DB_SERVICE_PASSWORD",
    "NAVER_CLIENT_ID", "NAVER_CLIENT_SECRET", "NGROK_TOKEN",
):
    os.environ[_secret_name] = userdata.get(_secret_name)
ENV_PATH = None
'''
    source = _replace_once(source, old, new, "Colab 보안 비밀 환경 설정")
    return source


def _replace_once(source: str, old: str, new: str, label: str) -> str:
    count = source.count(old)
    if count != 1:
        raise ValueError(f"{label} 연결 위치가 {count}건입니다. 최신 서비스 노트북인지 확인하세요.")
    return source.replace(old, new, 1)


def _replace_one_of(source: str, options: tuple[tuple[str, str], ...], label: str) -> str:
    """서비스 노트북 버전별 연결 위치 중 정확히 하나만 적용한다."""
    matches = [(old, new) for old, new in options if source.count(old) == 1]
    if len(matches) != 1:
        counts = [source.count(old) for old, _ in options]
        raise ValueError(
            f"{label} 연결 위치가 버전별로 {counts}건입니다. 최신 서비스 노트북인지 확인하세요."
        )
    old, new = matches[0]
    return source.replace(old, new, 1)


def integrate_service_cell(source: str) -> str:
    """최신 서비스 셀에 세션·실제 UI·작업 실행기를 연결한 코드를 반환한다."""
    if INTEGRATION_MARKER in source:
        compile(source, "<verifive-service-cell>", "exec")
        return source
    if SERVICE_CELL_MARKER not in source:
        raise ValueError("서비스 UI 셀이 아닙니다")

    ask_input_integrated = '''class AskInput(BaseModel):
    question: str
    compare: bool = False      # True면 근거 없는 일반 LLM 답변도 함께 생성
    compare_db: bool = False   # 최신 수집 없이 DB 기사만으로 답한 RAG도 생성
    session_id: str = ""       # 브라우저가 유지하는 대화 세션 ID


class ConversationResetInput(BaseModel):
    session_id: str = ""
'''
    source = _replace_one_of(
        source,
        (
            (
                '''class AskInput(BaseModel):
    question: str
    compare: bool = False      # True면 근거 없는 일반 LLM 답변도 함께 생성
    compare_db: bool = False   # 최신 수집 없이 DB 기사만으로 답한 RAG도 생성
''',
                ask_input_integrated,
            ),
            (
                '''class AskInput(BaseModel):
    question: str
    compare: bool = False      # True면 근거 없는 일반 LLM 답변도 함께 생성
    # compare_db: bool = False   # 최신 수집 없이 DB 기사만으로 답한 RAG도 생성
''',
                ask_input_integrated,
            ),
        ),
        "AskInput",
    )

    source = _replace_once(
        source,
        '''        job_id, text, compare = task
        try:
            _run_job(job_id, text, compare)
''',
        '''        job_id, text, compare, session_id = task
        try:
            _run_job(job_id, text, compare, session_id)
''',
        "작업 큐",
    )

    integration = '''
# ──────────────── 2-2 대화 이력·공통 웹 UI 통합 ────────────────
# VERIFIVE_2_2_RUNTIME_INTEGRATION
# 원본 ipynb는 바꾸지 않고 Colab 실행 시 이 코드가 메모리에서만 추가됩니다.
import importlib
import os
import subprocess
import sys
from pathlib import Path
from fastapi.responses import FileResponse

VERIFIVE_REPO_URL = os.environ.get(
    "VERIFIVE_REPO_URL",
    "https://github.com/Team-VeriFive/News-and-Document-Summarization-Fact-Checking-System.git",
)
VERIFIVE_REF = os.environ.get("VERIFIVE_REF", "main")
VERIFIVE_REPO_ROOT = Path(os.environ.get(
    "VERIFIVE_REPO_ROOT", "/content/verifive-2-2"
))
if not (VERIFIVE_REPO_ROOT / ".git").is_dir():
    subprocess.run([
        "git", "clone", "--depth", "1", "--branch", VERIFIVE_REF,
        VERIFIVE_REPO_URL, str(VERIFIVE_REPO_ROOT),
    ], check=True)

FOLLOWUP_ROOT = Path(os.environ.get(
    "VERIFIVE_FOLLOWUP_DIR",
    str(VERIFIVE_REPO_ROOT
        / "2_advancedProject/basicTasks/2-2 대화 이력 기반 질의응답 구현"),
))
WEB_ROOT = VERIFIVE_REPO_ROOT / "verifive-web"
RERANK_ROOT = VERIFIVE_REPO_ROOT / "2_advancedProject/challengeTasks/2. 검색 결과 재정렬 (Re-ranking)"
MONITORING_ROOT = VERIFIVE_REPO_ROOT / "2_advancedProject/challengeTasks/4. 서비스 운영 모니터링"
for required in (
    FOLLOWUP_ROOT / "followup" / "__init__.py",
    WEB_ROOT / "index.html",
    WEB_ROOT / "conversation_session.js",
    WEB_ROOT / "history.js",
    RERANK_ROOT / "reranking" / "__init__.py",
    MONITORING_ROOT / "monitoring" / "__init__.py",
    MONITORING_ROOT / "dashboard.html",
    MONITORING_ROOT / "schema.sql",
):
    if not required.is_file():
        raise FileNotFoundError(f"통합 실행 파일이 없습니다: {required}")
for package_root in (FOLLOWUP_ROOT, RERANK_ROOT, MONITORING_ROOT):
    if str(package_root) not in sys.path:
        sys.path.insert(0, str(package_root))

# 같은 Colab 커널에서 서비스를 재시작할 때도 새 커밋의 2-2 코드를 사용한다.
# 패키지만 다시 읽으면 하위 모듈의 이전 클래스가 남으므로 의존성 순서로 갱신한다.
import followup.conversation_memory
importlib.reload(followup.conversation_memory)
import followup.query_rewriter
importlib.reload(followup.query_rewriter)
import followup.service_integration
importlib.reload(followup.service_integration)
import followup.answer_quality
importlib.reload(followup.answer_quality)
import followup.conversation_job
importlib.reload(followup.conversation_job)
import followup
importlib.reload(followup)
from followup import (
    ConversationJobRunner,
    ConversationRuntime,
    rag_generator_llm,
    resolve_session_id,
    validate_session_id,
)
from followup.answer_quality import (
    ANSWER_COMPLETENESS_PROMPT,
    QUERY_LANGUAGE_PROMPT,
    guarded_search_plan,
)
# 같은 Colab 커널에서 서비스를 재시작할 때도 새 커밋의 저장 로직을 사용한다.
import monitoring.store
importlib.reload(monitoring.store)
import monitoring
importlib.reload(monitoring)
from monitoring import MetricsStore, NeonMetricsRepository, ServiceMonitor
# 같은 커널 재실행 때도 최신 검색 계약 어댑터를 사용하도록 캐시를 갱신합니다.
import reranking.reranker
importlib.reload(reranking.reranker)
import reranking
importlib.reload(reranking)
from reranking import CrossEncoderReranker, SearchDBReranker

# 최신 VectorSearchManager.search를 그대로 호출하면서 후보 수만 넓혀 재정렬합니다.
if os.environ.get("VERIFIVE_RERANK", "1") == "1":
    vector_search_manager = SearchDBReranker(
        vector_search_manager,
        CrossEncoderReranker(device="cuda"),
        candidate_k=int(os.environ.get("VERIFIVE_RERANK_CANDIDATES", "100")),
    )

# 셀 재실행 후에도 현재 프로세스의 누적 지표를 유지하고 Neon에 완료 요청을 기록합니다.
monitoring_store = globals().get("monitoring_store") or MetricsStore()
service_monitor = ServiceMonitor(
    store=monitoring_store,
    repository=NeonMetricsRepository(DATABASE),
)
service_monitor.initialize_storage()
service_monitor.instrument(globals())

# 셀을 다시 실행할 때도 프로세스가 살아 있다면 기존 대화를 유지합니다.
conversation_runtime = globals().get("conversation_runtime") or ConversationRuntime()

def _rewrite_with_existing_model(prompt):
    # 첫 후속 질문 전까지 기존 Qwen 모델 적재를 새로 유발하지 않습니다.
    return rag_generator_llm(_get_generator())(prompt)

# 원본 노트북 함수가 같은 전역 namespace를 참조하므로 실제 수집 경로에 적용됩니다.
# 셀을 반복 실행하는 경우에도 프롬프트와 검색 함수 래퍼가 중복되지 않게 합니다.
if QUERY_LANGUAGE_PROMPT not in _QUERY_GEN_SYSTEM_PROMPT:
    _QUERY_GEN_SYSTEM_PROMPT += QUERY_LANGUAGE_PROMPT
if ANSWER_COMPLETENESS_PROMPT not in SYSTEM_PROMPT:
    SYSTEM_PROMPT += ANSWER_COMPLETENESS_PROMPT
_original_build_search_plan = globals().get("_original_build_search_plan", build_search_plan)

def build_search_plan(question_text, config, generator):
    return guarded_search_plan(
        _original_build_search_plan, question_text, config, generator
    )

conversation_job_runner = ConversationJobRunner.from_namespace(
    globals(),
    runtime=conversation_runtime,
    rewrite_llm=_rewrite_with_existing_model,
)

def _run_job(job_id, text, compare, session_id):
    return conversation_job_runner.run(job_id, text, compare, session_id)

# Docker 없이 Colab FastAPI가 검증된 새 UI를 직접 제공합니다.
HTML = (WEB_ROOT / "index.html").read_text(encoding="utf-8")

'''
    source = _replace_once(
        source,
        "# ──────────────── FastAPI ────────────────\napp = FastAPI()\n",
        integration + "# ──────────────── FastAPI ────────────────\napp = FastAPI()\nservice_monitor.register_routes(app, (MONITORING_ROOT / 'dashboard.html').read_text(encoding='utf-8'))\n",
        "2-2 실행기",
    )

    ask_api_integrated = '''    job_id = uuid.uuid4().hex[:12]
    try:
        session_id = resolve_session_id(body.session_id, job_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    jobs[job_id] = {"status": "queued", "percent": 0, "stage": "대기 중", "error": None,
                    "result": None, "compare_db": body.compare_db}   # DB 전용 비교 여부를 작업에 기록
    _job_queue.put((job_id, question, body.compare, session_id))
    return {"job_id": job_id}
'''
    source = _replace_one_of(
        source,
        (
            (
                '''    job_id = uuid.uuid4().hex[:12]
    jobs[job_id] = {"status": "queued", "percent": 0, "stage": "대기 중", "error": None,
                    "result": None, "compare_db": body.compare_db}   # DB 전용 비교 여부를 작업에 기록
    _job_queue.put((job_id, question, body.compare))
    return {"job_id": job_id}
''',
                ask_api_integrated,
            ),
            (
                '''    job_id = uuid.uuid4().hex[:12]
    jobs[job_id] = {"status": "queued", "percent": 0, "stage": "대기 중", "error": None,
                    # "result": None, "compare_db": body.compare_db}   # DB 전용 비교 여부를 작업에 기록
                    "result": None}
    _job_queue.put((job_id, question, body.compare))
    return {"job_id": job_id}
''',
                ask_api_integrated,
            ),
        ),
        "질문 API",
    )

    routes = '''@app.post("/api/conversation/reset")
def conversation_reset(body: ConversationResetInput):
    try:
        session_id = validate_session_id(body.session_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    conversation_runtime.reset(session_id)
    return {"ok": True}


@app.get("/conversation_session.js")
def conversation_session_script():
    return FileResponse(
        WEB_ROOT / "conversation_session.js",
        media_type="text/javascript",
    )


@app.get("/history.js")
def conversation_history_script():
    return FileResponse(
        WEB_ROOT / "history.js",
        media_type="text/javascript",
    )


@app.get("/healthz")
def healthz():
    return {"ok": True}


'''
    db_freeze_anchor = '\n@app.post("/api/db/freeze")\n'
    if db_freeze_anchor in source:
        source = _replace_once(
            source,
            db_freeze_anchor,
            '\n' + routes + '@app.post("/api/db/freeze")\n',
            "대화 초기화·정적 스크립트 API",
        )
    else:
        source = _replace_once(
            source,
            '\n@app.get("/api/ask/status/{job_id}")\n',
            '\n' + routes + '@app.get("/api/ask/status/{job_id}")\n',
            "대화 초기화·정적 스크립트 API",
        )
    legacy_ngrok_auth = '\nngrok.set_auth_token(userdata.get("NGROK_TOKEN"))'
    if legacy_ngrok_auth in source:
        source = _replace_once(
            source,
            legacy_ngrok_auth,
        '\n# ngrok 인증 토큰은 위 조건부 설정에서만 저장합니다.',
        "ngrok 중복 인증",
    )
    compile(source, "<verifive-service-cell>", "exec")
    return source


def integrate_service_notebook(notebook: dict[str, Any]) -> dict[str, Any]:
    """원본 dict와 파일을 보존한 채 환경 설정과 서비스 셀을 통합한다."""
    integrated = copy.deepcopy(notebook)
    environment_matches = [
        cell for cell in integrated.get("cells", [])
        if cell.get("cell_type") == "code"
        and (
            ENVIRONMENT_MARKER in "".join(cell.get("source", []))
            or COLAB_ENV_MARKER in "".join(cell.get("source", []))
        )
    ]
    if len(environment_matches) != 1:
        raise ValueError(f"환경 설정 셀이 {len(environment_matches)}건입니다")
    environment_cell = environment_matches[0]
    environment_source = integrate_environment_cell("".join(environment_cell.get("source", [])))
    environment_cell["source"] = environment_source.splitlines(keepends=True)
    environment_cell["outputs"] = []
    environment_cell["execution_count"] = None

    model_matches = [
        cell for cell in integrated.get("cells", [])
        if cell.get("cell_type") == "code"
        and MODEL_CELL_MARKER in "".join(cell.get("source", []))
    ]
    if len(model_matches) != 1:
        raise ValueError(f"모델 적재 셀이 {len(model_matches)}건입니다")
    model_cell = model_matches[0]
    model_source = integrate_model_cell("".join(model_cell.get("source", [])))
    model_cell["source"] = model_source.splitlines(keepends=True)
    model_cell["outputs"] = []
    model_cell["execution_count"] = None

    matches = [
        cell for cell in integrated.get("cells", [])
        if cell.get("cell_type") == "code"
        and SERVICE_CELL_MARKER in "".join(cell.get("source", []))
    ]
    if len(matches) != 1:
        raise ValueError(f"서비스 UI 셀이 {len(matches)}건입니다")
    cell = matches[0]
    source = integrate_service_cell("".join(cell.get("source", [])))
    cell["source"] = source.splitlines(keepends=True)
    cell["outputs"] = []
    cell["execution_count"] = None
    return integrated
