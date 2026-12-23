# 심화 도전 2 — 검색 결과 재정렬(Re-ranking)

현재 **Neon PostgreSQL + pgvector의 BGE-M3 청크 검색**으로 후보를 넓게 가져온 뒤, `BAAI/bge-reranker-v2-m3` Cross-Encoder가 질문·본문 쌍을 다시 채점합니다. 하이브리드 검색 가중치를 바꾸는 방식이 아니라 현재 서비스의 `VectorSearchManager.search()` 결과 순서를 재정렬합니다.

```text
질문
  → 기존 search(top_k=100, min_score=0.2)
  → 동일 후보 100개에 대해
     ├─ 적용 전: pgvector 점수 순
     └─ 적용 후: Cross-Encoder 관련성 점수 순
  → 평가 시에만 기사 단위 중복 제거
  → Hit@1/3/5/10, MRR@10, 첫 정답 순위·처리 시간 비교
```

## 결과물과 검증 범위

- 재정렬 코드: `reranking/reranker.py`
- 평가 코드: `reranking/evaluation.py`
- 기존 평가 16문항: `eval_set.csv`
- Colab 한 셀 실행기: `VeriFive_도전2_재정렬평가.ipynb`
- 자동 테스트: `tests/`

`SearchDBReranker`는 기존 pgvector `search()`/`search_db()`뿐 아니라 기사·브리핑을 조합하는 최신 `EvidenceSearchManager.search(query)`도 지원합니다. 후자는 자체 설정으로 만든 결합 후보를 재정렬하며, 지원하지 않는 `article_ids` 등의 인자를 전달하지 않습니다. 최신 팀 main 기준 24개 자동 테스트가 통과했습니다. 실제 모델·Neon·GPU 결과는 아래 실행 기록과 구분합니다.

### 참고 기록 — 2026-12-10 Colab T4, 16문항

아래 수치는 과거 T4 실측이며 **이번 최신 main의 L4 검증 결과가 아닙니다.** 최신 L4 결과는 `results/colab_l4_261216/`에 별도 보관합니다.

| 지표 | 적용 전 | 적용 후 | 변화(후-전) |
| --- | ---: | ---: | ---: |
| Hit@1 | 0.9375 | 1.0000 | +0.0625 |
| Hit@3 | 1.0000 | 1.0000 | +0.0000 |
| Hit@5 | 1.0000 | 1.0000 | +0.0000 |
| Hit@10 | 1.0000 | 1.0000 | +0.0000 |
| MRR@10 | 0.9688 | 1.0000 | +0.0312 |

당시 Q07의 첫 정답 기사가 2위에서 1위로 올랐고 나머지 15문항의 첫 정답 순위는 유지됐습니다. 기존 검색 평균은 5,680.5 ms, 재정렬 평균은 7,738.2 ms였으며 모델 최초 적재 시간은 포함하지 않았습니다. 원본 요약·지표·문항별 수치는 `results/colab_t4_261210/`에 보관돼 있습니다.

### 실측 기록 — 2026-12-16 Colab L4, Neon, 16문항

커밋 `12c61b1`의 노트북을 L4에서 실행하고 같은 Neon 후보 100개를 적용 전후로 비교했습니다. 평가 시각은 2026-12-16 19:35:23+09:00이며 모델은 `BAAI/bge-reranker-v2-m3`, 실행 장치는 CUDA입니다. 모델 revision은 확인되지 않아 결과에 `unresolved`로 기록했습니다.

| 지표 | 적용 전 | 적용 후 | 변화(후-전) |
| --- | ---: | ---: | ---: |
| Hit@1 | 0.9375 | 1.0000 | +0.0625 |
| Hit@3 | 1.0000 | 1.0000 | +0.0000 |
| Hit@5 | 1.0000 | 1.0000 | +0.0000 |
| Hit@10 | 1.0000 | 1.0000 | +0.0000 |
| MRR@10 | 0.9688 | 1.0000 | +0.0312 |

16문항 모두 적용 전후에 정답이 순위 안에 있었습니다. Q07만 첫 정답 기사가 2위에서 1위로 올랐고 나머지 15문항은 1위를 유지했습니다. 모든 정답 URL이 평가 시점 DB에 존재했습니다. 기존 검색 평균은 244.0 ms, 재정렬 평균은 3,197.3 ms이며 모델 최초 적재 시간은 이 평균에서 제외했습니다.

원본 결과는 `results/colab_l4_261216/`의 요약·지표 CSV·문항별 CSV·전체 순위 JSONL에서 확인할 수 있습니다. 이 결과는 검색 순위 지표의 변화만 보여주며 답변 생성 품질 개선을 뜻하지는 않습니다.

### 실효성 판정 — 기존 16문항만으로는 불가

기존 평가셋은 **회귀 기준**으로는 유효하지만 Reranker 유지 근거로는 부족합니다. 기존 검색에서 정답이 1위인 문항이 15개, 2~3위인 문항이 1개이며 **4위 이하인 어려운 문항은 0개**입니다. 유일한 개선도 기존 2위였던 Q07이 1위가 된 것이므로, 전체 Hit@1 93.75%→100%만으로 평균 3,197.3 ms의 추가 지연을 정당화할 수 없습니다. 따라서 현재 판정은 `insufficient_hard_cases`이며 유지·제거 결론을 보류합니다.

파생 결과인 `results/colab_l4_261216/reranking_effectiveness.md`와 `reranking_by_baseline.csv`는 기존 원본 CSV·JSONL을 바꾸지 않고 문항을 다음 다섯 그룹으로 나눕니다.

- 기존 1위: Reranker 없이 이미 충분한 문항. 악화 여부를 확인합니다.
- 기존 2~3위: 상위 노출 개선은 가능하지만 그만큼 Reranker가 필요한지는 별도 판단합니다.
- 기존 4~10위 및 11위 이하: Reranker의 실익을 검증할 핵심 문항입니다.
- 후보 밖 누락: 같은 후보 안의 순서만 바꾸는 Reranker로 복구할 수 없으므로 기존 검색 재현율 문제로 분리합니다.

새 평가 문항은 기존 16문항과 독립적으로 작성한 뒤 기존 검색 순위를 보고 그룹별 결과를 보고합니다. **어려운 문항만 골라 전체 지표를 다시 계산하지 않습니다.** 최종 유지·조건적 적용·제거 결정은 4위 이하 문항의 개선 폭, 기존 상위 문항의 악화 수, 추가 지연을 함께 보고 내립니다. 어려운 문항에서 이득이 없으면 제거 또는 조건적 적용을 우선 검토하고, 이득이 있어도 지연과 악화가 서비스 기준에 맞는지 확인해야 합니다.

## Colab L4에서 실제 평가

[Colab에서 재정렬 평가 노트북 열기](https://colab.research.google.com/github/Team-VeriFive/News-and-Document-Summarization-Fact-Checking-System/blob/main/2_advancedProject/challengeTasks/2.%20%EA%B2%80%EC%83%89%20%EA%B2%B0%EA%B3%BC%20%EC%9E%AC%EC%A0%95%EB%A0%AC%20%28Re-ranking%29/VeriFive_%EB%8F%84%EC%A0%842_%EC%9E%AC%EC%A0%95%EB%A0%AC%ED%8F%89%EA%B0%80.ipynb)

1. **L4 GPU** 런타임을 선택합니다. 노트북은 장치명이 L4가 아니면 모델을 적재하기 전에 중단하며 T4·CPU 결과를 L4 결과로 기록하지 않습니다.
2. Colab 보안 비밀에 `DB_HOST`, `DB_NAME`, `DB_SERVICE_USER`, `DB_SERVICE_PASSWORD`를 등록하고 노트북 접근을 허용합니다.
3. 코드 셀 하나를 실행합니다. 최신 팀 `main`을 다운로드하고 원본 서비스 노트북에서 Neon 연결·BGE-M3 생성·`VectorSearchManager` 셀만 읽어 초기화합니다.
4. 실행이 끝나면 전체 비교표와 유지·제거 판정 리포트를 출력하고 결과 ZIP을 다운로드합니다. 새 결과는 `results/colab_l4_261223/`에 저장해 기존 실측을 덮어쓰지 않습니다. Qwen/vLLM·네이버 수집·ngrok·웹서버는 실행하지 않습니다.

실행 브랜치를 바꾸려면 `VERIFIVE_REPO_URL`, `VERIFIVE_REF` 환경 변수를 사용합니다. DB 비밀 값은 코드·결과 파일·PR·디스코드에 넣지 않습니다.

## 생성되는 결과

| 파일 | 내용 |
| --- | --- |
| `reranking_metrics.csv` | 적용 전·후·차이의 Hit@1/3/5/10, MRR@10 |
| `reranking_detail.csv` | 문항별 첫 정답 기사 순위, 기존 순위 그룹, 개선·악화 여부, 검색·재정렬 시간, DB 누락 정답 |
| `reranking_rankings.jsonl` | 문항별 적용 전후 전체 기사 순위와 원본·재정렬 점수 |
| `reranking_summary.md` | 실행 조건, 전체 비교표, 문항별 순위, DB 누락 목록 |
| `reranking_by_baseline.csv` | 기존 검색 순위 그룹별 문항 수, 적용 전후 지표, 개선·악화 수 |
| `reranking_effectiveness.md` | 어려운 문항의 실익, 후보 밖 누락, 추가 지연을 함께 본 유지·제거 판정 리포트 |

두 방법은 **같은 pgvector 후보**를 사용하므로 재정렬만의 순위 변화를 비교합니다. 지표는 기사 단위이며 복수 정답 중 가장 먼저 나온 정답 기사를 사용합니다. DB에 없는 정답 URL은 별도로 보고하고 해당 문항을 조용히 분모에서 제외하지 않습니다.

모델명, revision 확인 값, 장치, 후보 수, `min_score`, 실행 시각을 결과에 기록합니다. revision을 확인하지 못한 경우 `unresolved`로 표시합니다. 모델 최초 적재 시간과 문항별 재정렬 시간은 구분합니다.

## 실제 서비스 연결

2-2 통합 실행은 최신 `vector_search_manager`를 다음 어댑터로 감쌉니다. `VERIFIVE_RERANK=0`으로 끌 수 있고 `VERIFIVE_RERANK_CANDIDATES`로 후보 수를 바꿀 수 있습니다.

```python
from reranking.reranker import CrossEncoderReranker, SearchDBReranker

vector_search_manager = SearchDBReranker(
    vector_search_manager,
    CrossEncoderReranker(device="cuda"),
    candidate_k=100,
)

retrieved = vector_search_manager.search(
    query=text,
    article_ids=ids,
    top_k=4,
    min_score=0.2,
)
```

반환 항목에는 기존 `score` 외에 다음이 추가됩니다.

- `retrieval_score`: 기존 pgvector 점수
- `retrieval_rank`: 기존 후보 순위
- `rerank_score`: Cross-Encoder 점수
- `rank`: 최종 재정렬 순위

후보가 없으면 모델을 적재하지 않고 빈 목록을 반환합니다. 모델 로딩·추론 실패를 기존 순위로 조용히 대체하지 않습니다. `min_score` 미만이거나 처음 100개에 들지 못한 청크는 재정렬로 복구할 수 없습니다.

## VSCode에서 자동 테스트

```bash
python -m unittest discover -s tests -v
```

테스트는 가짜 Cross-Encoder와 가짜 `search()`/`search_db`를 사용합니다. GPU·모델 다운로드·Neon 접속 없이 원본 불변, 동점 순서, 점수 보존, 입력 오류, 기사 중복 제거, Hit/MRR 계산, 결과 저장, Colab 부트스트랩 구문을 확인합니다.
