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
| `followup/service_integration.py` | 기존 `_answer_question()`과 세션 메모리를 잇는 서비스 어댑터 |
| `followup/evaluation.py` | 3B·14B가 공통으로 쓰는 M01~M05 평가 문항과 저장 로직 |
| `followup/vllm_backend.py` | Qwen2.5-14B-Instruct-AWQ + vLLM L4 백엔드 |
| `followup/cli.py` | 실제 모델 평가 실행 및 문항별·평균 지연 시간 출력 |
| `ui/conversation_session.js` | 브라우저의 `session_id` 생성·재사용·재발급 |
| `tests/test_followup.py` | 핵심 로직 단위 테스트 |
| `tests/test_service_integration.py` | 서비스 연결, 세션 격리, 실패 미저장 테스트 |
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

전체 대화형 UI를 다시 만들 필요는 없습니다. 기존 결과 모달을 유지하면서 브라우저가 같은 `session_id`를 볼내고, 서버가 그 값을 대화 이력 저장소에 전달하면 됩니다.

```text
브라우저 localStorage의 session_id
  → /api/ask 요청의 session_id
  → jobs / queue / _run_job / _worker까지 동일하게 전달
  → ConversationRuntime.ask()
  → 후속 질문 재작성 → 기존 _answer_question()
  → 원문 질문·독립형 질문·답변·근거 기사 ID 저장
```

### 1. 서버 어댑터

`ConversationRuntime`은 서비스 수명 동안 유지되는 서버 전역 객체로 한 번만 만듭니다. `answer_fn`은 요청마다 `job_id`와 `compare`를 닫아두는 클로저로 만듭니다.

```python
from followup import (
    ConversationRuntime,
    ServiceAnswer,
    rag_generator_llm,
)

runtime = ConversationRuntime()
rewrite_llm = rag_generator_llm(_get_generator())

# 기존 요청 처리 안에서 job_id, text, compare, session_id를 받은 뒤:
def answer_fn(search_query):
    rag, retrieved, plain, info = _answer_question(
        job_id, search_query, compare
    )
    return ServiceAnswer(
        answer=rag.get("answer", ""),
        retrieved_doc_ids=info.get("article_ids", []),
        payload=(rag, retrieved, plain, info),
    )

outcome = runtime.ask(
    session_id=session_id,
    question=text,
    answer_fn=answer_fn,
    llm_fn=rewrite_llm,
)

if outcome.needs_clarification:
    # 검색·RAG를 실행하지 않고 되묻기 문장을 응답합니다.
    clarification = outcome.clarification_question
else:
    # 정상 처리 시 기존 응답 생성에 쓰던 값을 그대로 복원합니다.
    rag, retrieved, plain, info = outcome.payload
```

UI 응답에는 필요에 따라 `original_question`, `search_query`, `is_followup`을 추가할 수 있습니다. 기존 검색·RAG 코드와 결과 형식은 바꾸지 않습니다.

### 2. 요청과 작업 큐

원본 노트북의 `AskInput`에는 현재 `question`, `compare`, `compare_db`만 있으므로 `session_id: str`을 추가해야 합니다. `_run_job`, `_worker`의 큐 항목도 기존 `(job_id, text, compare)`에서 `session_id`를 포함하도록 함께 바뀌어야 하며, 중간에서 새 값을 만들면 대화가 이어지지 않습니다.

### 3. 브라우저

`ui/conversation_session.js`를 기존 페이지에서 읽은 뒤 `/api/ask` 요청 본문에 한 항목을 추가합니다.

```html
<script src="./conversation_session.js"></script>
<script>
  const requestBody = {
    question,
    compare,
    compare_db: compareDb,
    session_id: window.VeriFiveConversation.getSessionId(),
  };
</script>
```

같은 브라우저는 저장된 세션을 재사용하고, 새 대화를 시작할 때만 `resetSessionId()`를 호출합니다. localStorage가 차단된 환경에서는 페이지가 열린 동안만 유지되는 임시 세션을 사용합니다.

### 4. 아직 남은 작업

- 위 코드는 실제 서비스 호출 계약에 맞춘 연결 어댑터이며, 원본 노트북과 `verifive-web/index.html` 자체는 수정하지 않았습니다.
- `runtime.reset(session_id)`는 제공하지만 HTTP 세션 초기화 API와 UI 버튼은 아직 구현하지 않았습니다.
- 현재 메모리는 서버 프로세스 안에 저장되므로 여러 워커·서버 재시작 환경에서는 공용 저장소가 필요합니다.
- 실제 L4 14B 모델 적재와 최종 노트북 결합·배포 테스트는 별도로 진행해야 합니다.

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
