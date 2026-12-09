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
| `followup/evaluation.py` | 3B·14B가 공통으로 쓰는 M01~M05 평가 문항과 저장 로직 |
| `followup/vllm_backend.py` | Qwen2.5-14B-Instruct-AWQ + vLLM L4 백엔드 |
| `followup/cli.py` | 실제 모델 평가 실행 및 문항별·평균 지연 시간 출력 |
| `tests/test_followup.py` | 모델 없이 실행하는 단위 테스트 |

## VSCode에서 테스트

이 폴더를 VSCode 작업 폴더로 엽니다. 저장소 루트에서 아래 명령을 실행하면 됩니다.

```bash
code "2_advancedProject/basicTasks/2-2 대화 이력 기반 질의응답 구현"
python -m unittest discover -s tests -v
```

단위 테스트는 가짜 LLM을 사용하므로 GPU, 모델 다운로드, 외부 API가 필요 없습니다. 실제 모델 성능을 대신하는 결과는 아닙니다.

## 팀 서비스에 연결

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
