# 대화 맥락 기반 후속 질문 재작성

Colab 셀에 있던 2-2 기능을 VSCode에서 수정·테스트할 수 있는 Python 패키지로 옮긴 것입니다. 저장소의 원본 서비스 노트북은 변경하지 않습니다.

```text
사용자 질문 + 세션별 대화 이력
  → followup.rewrite()
  → 독립형 검색 질의 / 주제 전환 판별 / 필요 시 되묻기
  → 기존 하이브리드 검색
  → 기존 RAG 답변 생성
  → 원문 질문·독립형 질문·답변·근거 기사 ID를 같은 세션에 저장
```

## 팀원 각자 실제 서비스에서 확인

**PR 병합 전 확인용:** [Colab에서 2-2 통합 실행 노트북 열기](https://colab.research.google.com/github/sanghoon0504-gif/News-and-Document-Summarization-Fact-Checking-System/blob/feature/followup-service-ui-clean/2_advancedProject/basicTasks/2-2%20%EB%8C%80%ED%99%94%20%EC%9D%B4%EB%A0%A5%20%EA%B8%B0%EB%B0%98%20%EC%A7%88%EC%9D%98%EC%9D%91%EB%8B%B5%20%EA%B5%AC%ED%98%84/VeriFive_2-2_%ED%86%B5%ED%95%A9%EC%8B%A4%ED%96%89.ipynb)

이 노트북은 원본 서비스 노트북을 덮어쓰거나 전체 노트북 사본을 커밋하지 않습니다. `followup/notebook_integration.py`가 최신 원본을 읽어 **메모리에서만 서비스 셀을 통합**하고, `followup/colab_service_runner.py`가 모든 코드 셀을 순서대로 실행합니다. 실제 Neon DB, 네이버 기사 수집, BGE-M3, Qwen과 함께 2-2 세션 및 새 UI가 같은 FastAPI 서버에서 동작하며 Docker나 별도 로컬 프록시는 필요 없습니다.

실행 저장소를 바꾸려면 `VERIFIVE_REPO_URL`, `VERIFIVE_REF`, `VERIFIVE_REPO_ROOT` 환경 변수를 사용합니다.

1. Colab을 GPU 런타임으로 설정합니다.
2. Colab 보안 비밀에 `DB_HOST`, `DB_NAME`, `DB_SERVICE_USER`, `DB_SERVICE_PASSWORD`, `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET`, `NGROK_TOKEN`을 등록하고 노트북 접근을 허용합니다. 모델 접근이 필요하면 `ITF_TOKENS`도 등록합니다. 비밀 값은 코드·PR·디스코드에 넣지 않습니다.
3. 노트북의 코드 셀 하나를 실행하고 출력되는 ngrok 주소를 엽니다.
4. 첫 질문과 후속 질문을 차례로 입력합니다. 원문 질문과 독립형 검색 질의가 구분되고 대화 턴이 증가하는지 확인합니다.
5. `＋ 새 대화`를 누른 뒤 후속 질문 형태를 입력해 이전 세션을 사용하지 않는지 확인합니다.

예시는 `삼성전자의 HBM 공급 확대 소식을 알려줘.` → `그 회사의 최근 주가 전망도 알려줘.`입니다. 답변 품질이나 L4 지연 시간 평가와 별개로 세션 전달·재작성·초기화의 실제 서비스 동작을 확인하는 절차입니다.

## 파일

| 경로 | 역할 |
| --- | --- |
| `VeriFive_2-2_통합실행.ipynb` | 팀원이 Colab에서 여는 한 셀 실행 노트북 |
| `followup/notebook_integration.py` | 원본 서비스 셀에 세션·작업 큐·새 UI·초기화 API를 메모리에서 연결 |
| `followup/colab_service_runner.py` | 통합한 코드 셀을 현재 Colab 커널에서 순서대로 실행 |
| `followup/conversation_memory.py` | 세션별 최근 5턴 이력, 검색 문서 ID 보관 |
| `followup/query_rewriter.py` | 재작성 프롬프트, JSON 파싱, 검증·폼백 |
| `followup/service_integration.py` | 세션 메모리와 기존 답변 함수를 잇는 서비스 어댑터 |
| `followup/conversation_job.py` | DB·실시간 답변의 질의 통일, 되묻기 응답, 대화 메타데이터 |
| `followup/evaluation.py` | 3B·14B 공통 M01~M05 평가 문항과 저장 로직 |
| `followup/vllm_backend.py` | Qwen2.5-14B-Instruct-AWQ + vLLM L4 백엔드 |
| `followup/cli.py` | 실제 모델 평가 실행 및 문항별·평균 지연 시간 출력 |
| `ui/conversation_session.js` | 브라우저의 `session_id` 생성·재사용·재발급 |
| `tests/` | 재작성, 세션, 서비스 연결, 노트북 통합, 웹 연결 테스트 |

## 실제 서비스 연결 지점

`notebook_integration.py`는 최신 `2_advancedProject/notebooks/진짜_최종_제출(서비스배포용).ipynb`에서 서비스 UI 셀 하나만 찾아 다음을 연결합니다.

- `AskInput.session_id`와 `ConversationResetInput`
- `/api/ask` → 작업 큐 → `_worker` → `_run_job`까지 동일한 세션 ID 전달
- `_answer_question`, `_answer_db_only`, `_to_ui_payload`, `_judge_claim`을 재사용하는 `ConversationJobRunner`
- `POST /api/conversation/reset`, `GET /conversation_session.js`, `GET /healthz`
- Colab FastAPI가 `verifive-web/index.html`과 세션 스크립트를 직접 제공

원본 `.ipynb` 파일이나 다른 셀은 바꾸지 않으며, 최신 서비스 셀 구조가 달라져 연결 위치를 찾지 못하면 실행을 중단합니다. 수동으로 같은 연결을 적용해야 한다면 이 파일의 `integrate_service_cell()`에 들어 있는 코드가 기준입니다.

## VSCode에서 테스트

```bash
code "2_advancedProject/basicTasks/2-2 대화 이력 기반 질의응답 구현"
python -m unittest discover -s tests -v
node --test tests/test_conversation_session.js
```

Python 단위 테스트는 가짜 LLM을 사용하므로 GPU, 모델 다운로드, 외부 API가 필요 없습니다. JavaScript 테스트는 Node.js 내장 테스트 러너를 사용합니다. 둘 다 실제 모델 성능이나 최종 서비스 배포 검증을 대신하지 않습니다.

## 저수준 사용법

```python
from followup import SessionStore, Turn, rewrite

store = SessionStore(max_turns=5)
memory = store.get(session_id)
result = rewrite(user_question, memory, llm_fn=my_llm)

if result.needs_clarification:
    return result.clarification_question

docs = hybrid_search(result.search_query)
memory.add_turn(Turn(
    user_question=user_question,
    standalone_question=result.search_query,
    retrieved_doc_ids=[doc.id for doc in docs],
))
```

`my_llm`은 프롬프트 문자열을 받아 모델 응답 문자열을 반환하는 함수입니다. 기존 Qwen 호출부를 그대로 주입할 수 있고 재작성에는 `temperature=0`을 사용합니다.

## L4에서 14B 실측

```bash
pip install -U transformers accelerate vllm
python -m followup.cli --output results/rewrite_results_14b.jsonl
```

실행 전에 NVIDIA L4인지 검사하며 T4 등 다른 GPU에서는 모델을 적재하지 않고 중단합니다. 결과는 문항마다 즉시 JSONL에 저장되므로 중간 실패 시에도 완료된 문항의 원시 출력이 남습니다. 3B 예비 실험 결과를 14B 최종 성능으로 사용하지 않으며, 14B 수치는 L4에서 실제 생성된 JSONL로만 보고합니다.

## 현재 검증 범위와 제한

- 핵심 로직, JSONL 저장, 서비스 어댑터, 원본 보존형 노트북 통합과 정적 웹 연결은 자동 테스트로 확인합니다.
- JavaScript 세션 테스트와 브라우저 UI 흐름은 모의 API로 검증했습니다.
- 실제 Colab·Neon·Qwen·ngrok 통합 실행 결과는 실행 로그와 UI 확인을 마친 뒤 별도로 기록해야 하며, 단위 테스트 통과를 실제 서비스 검증으로 표시하지 않습니다.
- 대화 메모리는 서버 프로세스 안에 저장되므로 여러 워커·서버 재시작 환경에서는 공용 저장소가 필요합니다.
