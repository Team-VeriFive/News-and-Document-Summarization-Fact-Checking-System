# 심화 도전 2 — 검색 결과 재정렬(Re-ranking)

기존 **BGE-M3 질문 임베딩 + pgvector 청크 검색**으로 후보를 넓게 가져온 뒤, `BAAI/bge-reranker-v2-m3` Cross-Encoder가 질문·본문 쌍을 다시 채점합니다. 하이브리드 검색 가중치를 바꾸는 방식이 아니라, 현재 서비스가 실제 호출하는 `VectorSearchManager.search_db()`의 결과 순서를 재정렬합니다.

```text
질문
  → 기존 search_db(top_k=100, min_score=0.2)
  → 동일 후보 100개에 대해
     ├─ 적용 전: pgvector 점수 순
     └─ 적용 후: Cross-Encoder 관련성 점수 순
  → 평가 시에만 기사 단위 중복 제거
  → Hit@1/3/5/10, MRR@10, 첫 정답 순위·처리 시간 비교
```

## 결과물과 현재 검증 범위

- 재정렬 코드: `reranking/reranker.py`
- 평가 코드: `reranking/evaluation.py`
- 기존 평가 16문항: `eval_set.csv`
- Colab 한 셀 실행기: `VeriFive_도전2_재정렬평가.ipynb`
- 자동 테스트: `tests/`

**아래 수치는 2026-12-10 Colab T4와 실제 Neon DB에서 실행한 결과입니다. 로컬 단위 테스트 통과를 실제 모델 성능이나 서비스 실행 검증으로 간주하지 않습니다.**

### 실측 결과 — 16문항, 문항당 후보 청크 100개

| 지표 | 적용 전 | 적용 후 | 변화(후-전) |
| --- | ---: | ---: | ---: |
| Hit@1 | 0.9375 | 1.0000 | +0.0625 |
| Hit@3 | 1.0000 | 1.0000 | +0.0000 |
| Hit@5 | 1.0000 | 1.0000 | +0.0000 |
| Hit@10 | 1.0000 | 1.0000 | +0.0000 |
| MRR@10 | 0.9688 | 1.0000 | +0.0312 |

Q07의 첫 정답 기사가 2위에서 1위로 올랐고 나머지 15문항의 첫 정답 순위는 유지됐습니다. 모든 정답 URL이 평가 시점 DB에 존재했습니다. 기존 검색 평균은 5,680.5 ms, 재정렬 평균은 7,738.2 ms이며 모델 최초 적재 시간은 이 평균에 포함하지 않습니다. 실행 모델은 `BAAI/bge-reranker-v2-m3`, 장치는 `cuda:0`입니다. 이 실행에서는 모델 commit revision을 확인하지 못해 결과에 `unresolved`로 기록했습니다.

PR의 `results/colab_t4_261210/`에는 요약(`reranking_summary.md`), 전체 지표(`reranking_metrics.csv`), 문항별 수치(`reranking_detail.csv`)를 보관했습니다. 전체 순위(`reranking_rankings.jsonl`)와 원본 ZIP(`verifive_reranking_results.zip`)은 로컬 실행 산출물로 별도 보관했으며 PR에는 포함하지 않았습니다.

## Colab에서 실제 평가

[Colab에서 재정렬 평가 노트북 열기](https://colab.research.google.com/github/Team-VeriFive/News-and-Document-Summarization-Fact-Checking-System/blob/main/2_advancedProject/challengeTasks/2.%20%EA%B2%80%EC%83%89%20%EA%B2%B0%EA%B3%BC%20%EC%9E%AC%EC%A0%95%EB%A0%AC%20%28Re-ranking%29/VeriFive_%EB%8F%84%EC%A0%842_%EC%9E%AC%EC%A0%95%EB%A0%AC%ED%8F%89%EA%B0%80.ipynb)

1. GPU 런타임을 선택합니다. CPU도 동작할 수 있지만 16문항 × 최대 100개 후보의 재정렬 시간이 길어집니다.
2. Colab 보안 비밀에 `DB_HOST`, `DB_NAME`, `DB_SERVICE_USER`, `DB_SERVICE_PASSWORD`를 등록하고 노트북 접근을 허용합니다.
3. 코드 셀 하나를 실행합니다. 최신 팀 `main`을 다운로드하고 원본 서비스 노트북에서 DB 연결·BGE-M3 생성·`VectorSearchManager` 셀만 읽어 초기화합니다.
4. 실행이 끝나면 비교표를 출력하고 결과 ZIP을 다운로드합니다. Qwen/vLLM·네이버 수집·ngrok·웹서버는 실행하지 않습니다.

실행 브랜치를 바꾸려면 `VERIFIVE_REPO_URL`, `VERIFIVE_REF` 환경 변수를 사용합니다. DB 비밀 값은 코드·결과 파일·PR·디스코드에 넣지 않습니다.

## 생성되는 결과

| 파일 | 내용 |
| --- | --- |
| `results/reranking_metrics.csv` | 적용 전·후·차이의 Hit@1/3/5/10, MRR@10 |
| `results/reranking_detail.csv` | 문항별 첫 정답 기사 순위, 순위 변동, 검색·재정렬 시간, DB 누락 정답 |
| `results/reranking_rankings.jsonl` | 문항별 적용 전후 전체 기사 순위와 원본·재정렬 점수 |
| `results/reranking_summary.md` | 실행 조건, 비교표, 문항별 순위, DB 누락 목록 |

두 방법은 **같은 pgvector 후보**를 사용하므로 재정렬만의 순위 변화를 비교합니다. 지표는 기사 단위이며 복수 정답 중 가장 먼저 나온 정답 기사를 사용합니다. DB에 없는 정답 URL은 별도로 보고하고 해당 문항을 조용히 분모에서 제외하지 않습니다.

모델명, revision 확인 값, 장치, 후보 수, `min_score`, 실행 시각을 결과에 기록합니다. revision을 확인하지 못한 경우 `unresolved`로 표시합니다. 모델 최초 적재 시간과 문항별 재정렬 시간은 구분합니다.

## 실제 서비스 연결 방법

원본 서비스 노트북을 직접 바꾸지 않고 서비스 초기화 뒤에 어댑터를 연결할 수 있습니다.

```python
from reranking.reranker import CrossEncoderReranker, SearchDBReranker

reranker = CrossEncoderReranker()  # BAAI/bge-reranker-v2-m3
vector_search_manager = SearchDBReranker(
    vector_search_manager,
    reranker,
    candidate_k=100,
)

# 기존 호출부는 그대로 사용
retrieved = vector_search_manager.search_db(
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

후보가 없으면 모델을 적재하지 않고 빈 목록을 반환합니다. 모델 로딩·추론 실패를 기존 순위로 조용히 대체하지 않으므로 서비스 적용 전에 실제 지연 시간과 오류 처리 정책을 확인해야 합니다. `min_score` 미만이거나 처음 100개에 들지 못한 청크는 재정렬로 복구할 수 없습니다.

## VSCode에서 자동 테스트

이 디렉터리에서 실행합니다.

```bash
python -m unittest discover -s tests -v
```

테스트는 가짜 Cross-Encoder와 가짜 `search_db`를 사용합니다. GPU·모델 다운로드·Neon 접속 없이 원본 불변, 동점 순서, 점수 보존, 입력 오류, 기사 중복 제거, Hit/MRR 계산, 결과 저장, Colab 부트스트랩 구문을 확인합니다.
