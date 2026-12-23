# 대화 맥락 기반 후속 질문 재작성

Colab 셀에 있던 2-2 기능을 VSCode에서 수정·테스트할 수 있는 Python 패키지로 옮긴 것입니다. 최신 팀 서비스의 **Neon PostgreSQL + pgvector**, `VectorSearchManager.search()` 구조에 맞춰 원본 서비스 노트북을 메모리에서 통합합니다.

```text
사용자 질문 + 세션별 대화 이력
  → followup.rewrite()
  → 독립형 검색 질의 / 주제 전환 판별 / 필요 시 되묻기
  → 기존 검색·RAG 답변 생성
  → 원문 질문·독립형 질문·답변·근거 기사 ID를 같은 세션에 저장
  → 완료 답변을 evaluation.questions에 기록
```

이번 통합에는 심화 도전 2의 Cross-Encoder 재정렬과 도전 4의 운영 모니터링도 포함됩니다.

## 팀원 각자 실제 서비스에서 확인

**최신 main 실행용:** [Colab에서 2-2 통합 실행 노트북 열기](https://colab.research.google.com/github/Team-VeriFive/News-and-Document-Summarization-Fact-Checking-System/blob/main/2_advancedProject/basicTasks/2-2%20%EB%8C%80%ED%99%94%20%EC%9D%B4%EB%A0%A5%20%EA%B8%B0%EB%B0%98%20%EC%A7%88%EC%9D%98%EC%9D%91%EB%8B%B5%20%EA%B5%AC%ED%98%84/VeriFive_2-2_%ED%86%B5%ED%95%A9%EC%8B%A4%ED%96%89.ipynb)

이 노트북은 원본 서비스 노트북을 덮어쓰지 않습니다. `followup/notebook_integration.py`가 최신 원본을 읽어 **메모리에서만 서비스 셀을 통합**하고, `followup/colab_service_runner.py`가 모든 코드 셀을 순서대로 실행합니다. 실제 Neon DB, 네이버 기사 수집, BGE-M3, Qwen과 함께 2-2 세션 및 새 UI가 같은 FastAPI 서버에서 동작하며 Docker나 별도 로컬 프록시는 필요 없습니다.

실행 저장소를 바꾸려면 `VERIFIVE_REPO_URL`, `VERIFIVE_REF`, `VERIFIVE_REPO_ROOT` 환경 변수를 사용합니다.

1. Colab을 GPU 런타임으로 설정합니다. 이번 14B 검증은 **L4와 `Qwen2.5-14B-Instruct-AWQ`**만 사용하며 T4·CPU 결과를 대신 쓰지 않습니다.
2. Colab 보안 비밀에 `DB_HOST`, `DB_NAME`, `DB_SERVICE_USER`, `DB_SERVICE_PASSWORD`, `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET`, `NGROK_TOKEN`을 등록하고 노트북 접근을 허용합니다. 모델 접근이 필요하면 `ITF_TOKENS`도 등록합니다. 비밀 값은 코드·PR·디스코드에 넣지 않습니다.
3. 노트북의 코드 셀 하나를 실행하고 출력되는 ngrok 주소를 엽니다.
4. 첫 질문과 후속 질문을 차례로 입력합니다. 원문 질문과 독립형 검색 질의가 구분되고 대화 턴이 증가하는지 확인합니다.
5. `＋ 새 대화`를 누른 뒤 후속 질문 형태를 입력해 이전 세션을 사용하지 않는지 확인합니다.
6. `대화기록`에서 저장된 질문을 선택해 당시의 답변과 출처가 다시 표시되는지 확인합니다. 이 조회는 `/api/ask` 없이 기존 `/api/history` API만 사용합니다.
7. 상단 `운영 모니터링` 또는 `/monitoring`에서 요청·검색·생성·전체 시간과 오류 기록을 확인합니다.

예시는 `삼성전자의 HBM 공급 확대 소식을 알려줘.` → `그 회사의 최근 주가 전망도 알려줘.`입니다. 답변 품질 평가와 별개로 세션 전달·재작성·초기화의 실제 서비스 동작을 확인하는 절차입니다.

## 파일

| 경로 | 역할 |
| --- | --- |
| `VeriFive_2-2_통합실행.ipynb` | 팀원이 Colab에서 여는 한 셀 실행 노트북 |
| `followup/notebook_integration.py` | 원본 서비스 셀에 세션·재정렬·모니터링·새 UI를 메모리에서 연결 |
| `followup/colab_service_runner.py` | 통합한 코드 셀을 현재 Colab 커널에서 순서대로 실행 |
| `followup/conversation_memory.py` | 세션별 최근 5턴 이력, 검색 문서 ID 보관 |
| `followup/query_rewriter.py` | 재작성 프롬프트, JSON 파싱, 검증·폼백 |
| `followup/service_integration.py` | 세션 메모리와 기존 답변 함수를 잇는 서비스 어댑터 |
| `followup/conversation_job.py` | 질의 통일, 되묻기 응답, 대화 메타데이터, `evaluation.questions` 저장 |
| `followup/evaluation.py` | 3B·14B 공통 M01~M05 재작성 점검 문항과 저장 로직 |
| `followup/quality_evaluation.py` | 같은 후보 풀의 원문/재작성 검색 및 답변 보정 전후 기록 |
| `evaluation/` | 사람 검수 문항 형식, 검색·답변 평가기, L4 실행 절차 |
| `followup/vllm_backend.py` | Qwen2.5-14B-Instruct-AWQ + vLLM L4 백엔드 |
| `followup/cli.py` | 실제 모델 평가 실행 및 문항별·평균 지연 시간 출력 |
| `ui/conversation_session.js` | 브라우저의 `session_id` 생성·재사용·재발급 |
| `ui/history.js` | 저장된 질문·답변 목록 및 상세 조회, 응답·UUID 검증 |
| `tests/` | 재작성, 세션, 기록 조회, 서비스 연결, 노트북 통합, 웹 연결 테스트 |

## 실제 서비스 연결 지점

`notebook_integration.py`는 최신 `2_advancedProject/notebooks/진짜_최종_제출(서비스배포용).ipynb`에서 서비스 UI 셀 하나만 찾아 다음을 연결합니다.

- `AskInput.session_id`와 `ConversationResetInput`
- `/api/ask` → 작업 큐 → `_worker` → `_run_job`까지 동일한 세션 ID 전달
- `_answer_question`, `_to_ui_payload`, `_judge_claim`, `save_answer`를 재사용하는 `ConversationJobRunner`
- 최신 서비스에서 제거된 `_answer_db_only`, `_db_only_payload`는 선택 기능으로 처리하고, DB-only 비교 요청 시 명확한 오류 반환
- `POST /api/conversation/reset`, `GET /conversation_session.js`, `GET /history.js`, `GET /healthz`
- 기존 `GET /api/history`, `GET /api/history/{public_id}`를 새 UI의 대화기록 목록·다시 보기에 연결
- `BAAI/bge-reranker-v2-m3` 재정렬: 기본 후보 100개, `VERIFIVE_RERANK=0`으로 비활성화, `VERIFIVE_RERANK_CANDIDATES`로 후보 수 변경
- `GET /monitoring`, `GET /api/monitoring/summary`, `GET /api/monitoring/recent`
- Colab FastAPI가 `verifive-web/index.html`과 세션·기록 스크립트를 직접 제공

원본 `.ipynb` 파일이나 다른 셀은 바꾸지 않으며, 최신 서비스 셀 구조가 달라져 연결 위치를 찾지 못하면 실행을 중단합니다. 수동으로 같은 연결을 적용해야 한다면 이 파일의 `integrate_service_cell()`에 들어 있는 코드가 기준입니다.

## VSCode에서 테스트

```bash
code "2_advancedProject/basicTasks/2-2 대화 이력 기반 질의응답 구현"
python -m unittest discover -s tests -v
node --test tests/test_conversation_session.js tests/test_history.js
```

2026-12-17 최신 main 기준 작업본에서 Python 43개와 JavaScript 10개 테스트가 통과했습니다. 재정렬 24개와 모니터링 Python 7개·대시보드 JavaScript 2개 회귀 테스트를 포함한 PR 전체 검증은 Python 74개·JavaScript 12개, 총 86개입니다. 기록 조회 JavaScript 테스트에는 임시 로컬 HTTP 서버를 통한 실제 GET 요청·응답 검증도 포함됩니다. Python 단위 테스트는 가짜 LLM을 사용하므로 GPU, 모델 다운로드, 외부 API가 필요 없습니다. 실제 모델 성능이나 최종 서비스 검증을 대신하지 않습니다.

## 저수준 사용법

```python
from followup import SessionStore, Turn, rewrite

store = SessionStore(max_turns=5)
memory = store.get(session_id)
result = rewrite(user_question, memory, llm_fn=my_llm)

if result.needs_clarification:
    return result.clarification_question

docs = vector_search_manager.search(result.search_query)
memory.add_turn(Turn(
    user_question=user_question,
    standalone_question=result.search_query,
    retrieved_doc_ids=[doc.get("article_id") or doc.get("url") for doc in docs],
))
```

`my_llm`은 프롬프트 문자열을 받아 모델 응답 문자열을 반환하는 함수입니다. 기존 Qwen 호출부를 그대로 주입할 수 있고 재작성에는 `temperature=0`을 사용합니다.

## L4에서 14B 재작성 실측

```bash
pip install -U transformers accelerate vllm
python -m followup.cli --output results/rewrite_results_14b.jsonl
```

실행 전에 NVIDIA L4인지 검사하며 T4 등 다른 GPU에서는 모델을 적재하지 않고 중단합니다. 결과는 문항마다 즉시 JSONL에 저장되므로 중간 실패 시에도 완료된 문항의 원시 출력이 남습니다. 3B 예비 실험 결과를 14B 최종 성능으로 사용하지 않으며, 14B 수치는 L4에서 실제 생성된 JSONL로만 보고합니다.

## 2026-12-16 L4·Neon 통합 실측

실행 커밋 `1723723`, NVIDIA L4, `Qwen/Qwen2.5-14B-Instruct-AWQ` 환경에서 첫 질문 → 같은 세션 후속 질문 → 새 세션 후속형 질문을 실제 FastAPI 서비스로 실행했습니다.

| 구분 | job_id | 턴 | 후속 질문 | 전체(ms) | 생성(ms) | 검색(ms) |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| 첫 질문 | `110914e9990a` | 1 | 아님 | 22,502.2 | 5,270.6 | 8,931.994 |
| 같은 세션 후속 질문 | `7e1f79a1bd0e` | 2 | 예 | 26,126.8 | 12,370.51 | 2,982.315 |
| 새 세션 후속형 질문 | `4ae3624b5e84` | 1 | 아님 | 15,840.2 | 9,358.88 | 2,355.353 |

같은 세션의 `그 회사의 최근 주가 전망도 알려줘.`는 `삼성전자의 최근 주가 전망은 무엇인가요?`로 재작성됐고, 새 세션에서는 원문이 유지됐습니다. 세 요청 모두 성공했으며 `evaluation.service_metrics`와 `evaluation.questions`의 실제 행을 Neon에서 SELECT해 질의·턴·플래그·지연 시간이 일치함을 확인했습니다. 원시 응답과 요약은 저장소 루트 `results/colab_l4_261216/`에 보관합니다.

## 2026-12-17 저장된 Q&A 다시 보기 검증

실행 커밋 `7894181`, NVIDIA L4, `Qwen/Qwen2.5-14B-Instruct-AWQ` 환경에서 새 통합 UI와 실제 FastAPI·Neon을 연결해 첫 질문 → 같은 세션 후속 질문 → 새 세션 후속형 질문을 실행했습니다.

| 구분 | job_id | public_id | 턴 | 후속 질문 | 출처 |
| --- | --- | --- | ---: | --- | ---: |
| 첫 질문 | `d1e71938d85f` | `01a28162-6e97-7b03-a4c8-f915c7f10c7b` | 1 | 아님 | 3 |
| 같은 세션 후속 질문 | `cf626f4c2cd1` | `01a28163-486a-7958-9b29-120f23d020f9` | 2 | 예 | 4 |
| 새 세션 후속형 질문 | `00f3472f2415` | `01a28163-ce35-7dac-8cca-ae5b3b8b0fb7` | 1 | 아님 | 3 |

같은 세션의 후속 질문은 `삼성전자의 최근 주가 전망은 무엇인가요?`로 재작성됐고 새 세션에서는 원문이 유지됐습니다. 세 건 모두 `evaluation.questions`를 직접 SELECT해 원문 질문, 답변 본문 SHA-256, 출처 수, 턴, 후속 플래그, verdict가 원래 Q&A 응답과 일치함을 확인했습니다. `GET /api/history/{public_id}`의 질문·전체 답변·출처도 각각 원래 응답과 일치했습니다.

실제 Chrome UI에서도 대화기록 목록의 세 건, 저장된 답변·출처 상세, 참조 구절을 확인했습니다. 상세 조회는 `/api/history/{public_id}`만 호출하고 `/api/ask`는 호출하지 않았으며, 과거 답변을 열어도 입력 중인 문장과 현재 세션 ID가 유지됐습니다. 페이지 새로고침 후에도 세션 ID와 대화기록 목록이 복구되고 상세를 다시 열 수 있었습니다. 원시 응답, Neon SELECT 대조, UI 관찰 결과와 화면 증거는 저장소 루트 `results/colab_l4_261217/`에 보관합니다.

## 2026-12-17 최신 main 통합·저장 Q&A 최종 검증

실행 커밋 `465dee2`, NVIDIA L4, `Qwen/Qwen2.5-14B-Instruct-AWQ` 환경에서 최신 `EvidenceSearchManager.search(query)` 계약과 같은 Colab 커널 재실행 시 재정렬 모듈 reload를 적용해 첫 질문 → 같은 세션 후속 질문 → 새 세션 후속형 질문을 다시 검증했습니다.

| 구분 | job_id | public_id | 턴 | 후속 질문 | verdict | 출처 | 전체(ms) | 생성(ms) |
| --- | --- | --- | ---: | --- | --- | ---: | ---: | ---: |
| 첫 질문 | `08fcb315bfcd` | `01a2831c-1201-75ad-8acc-30497022256b` | 1 | 아님 | `TRUE` | 3 | 36,620.0 | 5,735.52 |
| 같은 세션 후속 질문 | `d821909273e5` | `01a28323-08b3-7053-a74a-72fdc73c8871` | 2 | 예 | 없음 | 4 | 41,001.3 | 6,229.57 |
| 새 세션 후속형 질문 | `1fc21a02681b` | `01a28323-b011-7521-8b5b-0d639139f26e` | 1 | 아님 | `INSUFFICIENT` | 4 | 20,711.5 | 4,598.01 |

같은 세션의 후속 질문은 `삼성전자의 최근 주가 전망은 무엇인가요?`로 재작성됐고 새 세션에서는 원문이 유지됐습니다. `evaluation.questions`를 직접 SELECT해 원문 질문, 답변 본문 SHA-256, 출처 수, 턴, 후속 플래그, verdict가 API 응답과 일치함을 확인했습니다. `evaluation.service_metrics`의 상태·전체/생성/검색 지연·출처 수·후속 플래그도 대조했습니다.

실제 Chrome UI에서는 첫 질문의 `사실`, 판정값이 없는 후속 질문의 배지 없음, 새 대화의 `근거 부족`을 확인했습니다. 판정값이 없는 기록에 기계적으로 붙던 `Q&A` fallback 배지는 제거했으며, 저장 Q&A와 후속 질문 기능 자체는 기본 2-2 요구사항이므로 유지합니다. 저장 답변·출처 4건·참조 구절 4개·인용 검사 통과 표시를 확인했고, 상세 조회는 `/api/ask` 없이 `/api/history/{public_id}`만 호출했습니다. 상세를 열기 전 입력 중이던 문장과 세션 ID가 유지되며, 새로고침 후에도 세션 ID와 기록 목록이 복구됩니다.

수정 전 실패 이력 `eaf556c4808c`, `634a46b0ca7d`는 각각 구형 `article_ids` 전달과 같은 커널의 구형 모듈 캐시 때문에 `관련 구절 검색 중 · TypeError`가 발생한 건입니다. 모니터링에 남은 오류 2건은 이 이력이며 최종 성공 3건과 구분합니다. 모니터링의 다른 성공 요청 `9d2cc688282d`도 이번 최종 검증 3건에 포함하지 않았습니다.

원시 응답, API·Neon 자동 대조 스크립트와 리포트, UI 관찰 결과와 화면 증거는 저장소 루트 `results/colab_l4_261217_final/`에 보관합니다. 제출하지 않은 textarea draft는 새로고침 시 복원되지 않는 비차단 제한이 남아 있습니다. 재정렬 점수는 외부 API·UI payload에 노출되지 않아 이번 실측에서는 최신 검색 계약으로 요청이 성공한다는 사실과 단위 테스트만 확인했으며 점수 전파를 검증한 것은 아닙니다. 별도 브리핑 업데이트의 `DEV_DATABASE no password supplied` 경고는 이 Q&A·모니터링 Neon 연결과 무관한 범위 밖 비차단 사항입니다.

## 원문 vs 재작성 검색·답변 품질 평가

`evaluation/README.md`의 절차에 따라 사람이 확인한 정답 문서 ID가 있는 개발/홀드아웃 문항을 분리하고, 같은 후보 풀에서 원문 질문과 재작성 질문의 Hit@k·MRR·nDCG를 비교할 수 있습니다. 미검수 문항은 지표에서 제외하며 검색 결과 0건이어도 빈 순위 목록으로 기록합니다. 답변 품질은 저장된 같은 RAG 결과에 `normalize_rag_result()`를 적용한 전후를 비교합니다. 이 도구만으로 실제 L4 품질 개선이 입증된 것은 아니며, 최종 수치는 실제 L4·Neon 실행 결과로만 보고합니다.

## 현재 검증 범위와 제한

- 핵심 로직, JSONL 저장, 서비스 어댑터, 원본 보존형 노트북 통합과 정적 웹 연결은 자동 테스트로 확인했습니다.
- 위 실측은 세션·재작성·기록 동작을 검증한 것이며 답변 품질 개선을 뜻하지 않습니다. 서비스 UI 응답에는 재정렬 점수가 없으므로 도전 2의 순위 지표는 전용 평가 노트북 결과로 별도 확인합니다.
- 대화 메모리와 대시보드 집계는 서버 프로세스 안에 저장되므로 여러 워커·서버 재시작 환경에서는 공용 저장소가 필요합니다.
- 모니터링은 질문·답변 원문을 수집하지 않지만, 2-2 평가용 `save_answer`는 기존 서비스 계약에 따라 원문 질문과 답변 결과를 `evaluation.questions`에 저장합니다.
- 3-3 최종 통합·배포는 이번 범위가 아니며, 대화기록 정적 파일 제공에 필요한 웹 컨테이너 복사·프록시 설정만 포함합니다.
