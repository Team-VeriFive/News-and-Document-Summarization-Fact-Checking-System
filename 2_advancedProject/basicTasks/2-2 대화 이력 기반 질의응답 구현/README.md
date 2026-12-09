# 대화 맥락 기반 후속 질문 재작성

Colab 셀에 있던 2-2 기능을 VSCode에서 수정·테스트할 수 있는 Python 패키지로 옮긴 것입니다. 기존 서비스 노트북은 변경하지 않았습니다.

```text
사용자 질문 + 세션별 대화 이력
  → followup.rewrite()
  → 독립형 검색 질의 / 주제 전환 판별 / 필요 시 되묻기
  → 하이브리드 검색
  → RAG 답변 생성
```

## 파일

| 경로 | 역할 |
| --- | --- |
| `followup/conversation_memory.py` | 세션별 최근 5턴 이력, 검색 문서 ID 보관 |
| `followup/query_rewriter.py` | 재작성 프롬프트, JSON 파싱, 검증·폼백 |
| `followup/service_integration.py` | 세션 메모리와 기존 답변 함수를 잇는 서비스 어댑터 |
| `followup/conversation_job.py` | 기존 `_run_job`을 대체할 모듈형 작업 실행기, DB·실시간 답변의 질의 통일, 되묻기 응답 |
| `followup/evaluation.py` | 3B·14B가 공통으로 쓰는 M01~M05 평가 문항과 저장 로직 |
| `followup/vllm_backend.py` | Qwen2.5-14B-Instruct-AWQ + vLLM L4 백엔드 |
| `followup/cli.py` | 실제 모델 평가 실행 및 문항별·평균 지연 시간 출력 |
| `ui/conversation_session.js` | 브라우저의 `session_id` 생성·재사용·재발급 |
| `tests/test_followup.py` | 핵심 로직 단위 테스트 |
| `tests/test_service_integration.py` | 서비스 연결, 세션 격리, 모델 실패 폼백 테스트 |
| `tests/test_conversation_job.py` | 모듈형 작업 실행기의 후속 질문·DB 비교·되묻기 테스트 |
| `tests/test_web_integration.py` | 실제 웹 UI·Nginx·세션 스크립트 연결 테스트 |
| `tests/test_conversation_session.js` | 브라우저 세션 유지·저장소 차단 대응 테스트 |

## VSCode에서 테스트

이 디렉터리를 VSCode 작업 디렉터리로 엽니다. 저장소 루트에서 아래 명령을 실행하면 됩니다.

```bash
code "2_advancedProject/basicTasks/2-2 대화 이력 기반 질의응답 구현"
python -m unittest discover -s tests -v
node --test tests/test_conversation_session.js
```

Python 단위 테스트는 가짜 LLM을 사용하므로 GPU, 모델 다운로드, 외부 API가 필요 없습니다. JavaScript 테스트는 Node.js 내장 테스트 러너를 사용합니다. 둘 다 실제 모델 성능이나 최종 서비스 배포 검증을 대신하는 결과는 아닙니다.

## 팀 서비스에 연결

대상은 최신 `2_advancedProject/notebooks/진짜_최종_제출(서비스배포용).ipynb`입니다. 회의에서 정한 대로 **통째 ipynb 변경은 커밋하지 않고**, `followup/*.py`에 로직을 둔 채 통합 담당자가 아래 최소 연결 코드만 메인 노트북에 넣습니다.

> 현재 저장소의 메인 노트북에는 아래 코드가 아직 들어가 있지 않습니다. 따라서 `main` 노트북만 실행하면 후속 질문 재작성과 새 대화 초기화 API는 아직 동작하지 않습니다.

```text
브라우저 localStorage의 session_id
  → /api/ask 요청의 session_id
  → queue / _worker / _run_job까지 동일하게 전달
  → ConversationJobRunner.run()
  → 후속 질문 재작성 → 기존 _answer_question()
  → 원문 질문·독립형 질문·답변·근거 기사 ID 저장
```

### 1. 요청 모델과 작업 큐

서비스 셀 위쪽의 `AskInput`에 세션 필드를 추가하고, 초기화 요청 모델을 정의합니다.

```python
class AskInput(BaseModel):
    question: str
    compare: bool = False
    compare_db: bool = False
    session_id: str = ""


class ConversationResetInput(BaseModel):
    session_id: str = ""
```

`_worker`의 큐 항목은 3개에서 4개로 바꿉니다. 중간에서 새 세션을 만들면 대화가 끊깁니다.

```python
job_id, text, compare, session_id = task
_run_job(job_id, text, compare, session_id)
```

### 2. 모듈형 작업 실행기 연결

`_to_ui_payload()` 정의가 끝난 뒤, FastAPI 앱을 만들기 전에 아래를 넣습니다. 이 위치여야 `_answer_question`, `_answer_db_only`, `_to_ui_payload`, `_judge_claim`이 모두 준비된 상태입니다. 기존 `_run_job` 아래를 지우지 않고 마지막 정의만 바꾸는 최소 연결 방식입니다.

```python
import os
import subprocess
import sys
from pathlib import Path
from fastapi.responses import FileResponse

# 최신 서비스 노트북은 Drive를 마운트하지 않으므로 GitHub에서 모듈을 가져옵니다.
# PR 병합 전 검증은 저장소 URL과 브랜치를 해당 PR의 값으로 바꿉니다.
VERIFIVE_REPO_URL = os.environ.get(
    "VERIFIVE_REPO_URL",
    "https://github.com/Team-VeriFive/News-and-Document-Summarization-Fact-Checking-System.git",
)
VERIFIVE_REF = os.environ.get("VERIFIVE_REF", "main")
VERIFIVE_REPO_ROOT = Path("/content/verifive-followup-repo")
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
if not FOLLOWUP_ROOT.is_dir():
    raise FileNotFoundError(f"대화 이력 모듈 경로를 찾을 수 없습니다: {FOLLOWUP_ROOT}")
if str(FOLLOWUP_ROOT) not in sys.path:
    sys.path.insert(0, str(FOLLOWUP_ROOT))

from followup import (
    ConversationJobRunner,
    ConversationRuntime,
    rag_generator_llm,
    resolve_session_id,
    validate_session_id,
)

# 셀을 다시 실행하면 기존 대화는 유지합니다.
conversation_runtime = globals().get("conversation_runtime") or ConversationRuntime()

def _rewrite_with_existing_model(prompt):
    # 첫 후속 질문이 올 때까지 Qwen 모델 적재를 늦춥니다.
    return rag_generator_llm(_get_generator())(prompt)

conversation_job_runner = ConversationJobRunner.from_namespace(
    globals(),
    runtime=conversation_runtime,
    rewrite_llm=_rewrite_with_existing_model,
)

def _run_job(job_id, text, compare, session_id):
    return conversation_job_runner.run(job_id, text, compare, session_id)
```

`ConversationJobRunner`가 DB 전용 비교와 실시간 수집에 같은 독립형 질의를 넣고, 되묻기일 때는 검색·RAG·사실 판정을 모두 생략하고, 정상 답변만 세션에 저장합니다.

### 3. FastAPI 진입점과 초기화 API

기존 `ask()`에서 `job_id`를 만든 직후에 세션을 확정하고, 큐에도 같이 넣습니다. 세션이 없는 구버전 클라이언트는 작업별 독립 세션을 사용하므로 기존 동작이 유지됩니다.

```python
job_id = uuid.uuid4().hex[:12]
try:
    session_id = resolve_session_id(body.session_id, job_id)
except ValueError as exc:
    raise HTTPException(status_code=400, detail=str(exc))

jobs[job_id] = {
    "status": "queued", "percent": 0, "stage": "대기 중", "error": None,
    "result": None, "compare_db": body.compare_db,
}
_job_queue.put((job_id, question, body.compare, session_id))
return {"job_id": job_id}
```

`ask_status()` 뒤에 초기화 API를 추가합니다.

```python
@app.post("/api/conversation/reset")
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
        FOLLOWUP_ROOT / "ui" / "conversation_session.js",
        media_type="text/javascript",
    )
```

### 4. 브라우저와 정적 웹

`verifive-web/index.html`에는 이미 다음 연결이 들어가 있습니다.

- `/api/ask` 요청 본문에 `window.VeriFiveConversation.getSessionId()` 전달
- 후속 질문의 독립형 검색 질의와 대화 턴 수 표시
- 되묻기 전용 결과 표시 및 질문 입력 유지
- `＋ 새 대화` 버튼으로 서버 이력 초기화 후 새 세션 발급
- 질문 제출 후 입력창 초기화

`Dockerfile`과 `default.conf.template`도 `/conversation_session.js` 제공과 `/api/conversation/reset` 전달을 포함합니다. 노트북 내장 UI를 직접 배포한다면 같은 HTML과 스크립트를 사용해야 하며, 정적 웹만 바꾸고 위 서버 연결을 빼면 후속 질문 기능은 완성되지 않습니다.

### 5. 아직 남은 작업

- 통합 담당자가 위 최소 연결 코드를 최신 메인 노트북에 넣고 전체 셀을 실행해야 합니다.
- 현재 메모리는 서버 프로세스 안에 저장되므로 여러 워커·서버 재시작 환경에서는 공용 저장소가 필요합니다.
- Docker 빌드와 실제 Colab/ngrok/Cloud Run 연동은 별도 검증이 필요합니다.
- 실제 L4 14B 전체 서비스 검증 전까지는 단위 테스트와 브라우저 모의 API 검증으로만 완료 범위를 한정해야 합니다.

### 저수준 사용법

서비스 어댑터 없이 재작성 기능만 사용할 수도 있습니다.

```python
from followup import SessionStore, Turn, rewrite

store = SessionStore(max_turns=5)
memory = store.get(session_id)
result = rewrite(user_question, memory, llm_fn=my_llm)

if result.needs_clarification:
    return result.clarification_question

docs = hybrid_search(result.search_query)
memory.add_turn(
    Turn(
        user_question=user_question,
        standalone_question=result.search_query,
        retrieved_doc_ids=[doc.id for doc in docs],
    )
)
```

`my_llm`은 프롬프트 문자열을 받아 모델 응답 문자열을 반환하는 함수입니다. 기존 Qwen 호출부를 그대로 주입할 수 있고, 재작성에는 `temperature=0`을 사용합니다.

## L4에서 14B 실측

```bash
pip install -U transformers accelerate vllm
python -m followup.cli --output results/rewrite_results_14b.jsonl
```

실행 전에 NVIDIA L4인지 검사하며 T4 등 다른 GPU에서는 모델을 적재하지 않고 중단합니다. 결과는 문항마다 즉시 JSONL에 저장되므로 중간 실패 시에도 완료된 문항의 원시 출력이 남습니다.

저장 항목: 원문 질문, 정답 독립 질문, 실제 재작성, 후속 여부, 되묻기 여부, 폼백 여부, 오류, 문항별 지연 시간. CLI 마지막에 후속 판별 정확도·폼백 건수·평균 지연 시간을 출력합니다.

## 현재 검증 범위

- 이식 후 핵심 로직과 JSONL 저장은 로컬 단위 테스트로 검증합니다.
- 3B 예비 실험 결과를 14B 최종 성능으로 사용하지 않습니다.
- 14B 수치는 L4에서 CLI를 실제 실행해 생성된 JSONL로만 보고합니다.
