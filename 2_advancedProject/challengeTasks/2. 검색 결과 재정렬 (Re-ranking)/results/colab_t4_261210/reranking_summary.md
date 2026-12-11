# VeriFive 검색 결과 재정렬 적용 전후 비교

## 실행 조건

- 실행 시각: 2026-12-10T17:38:33.344459+09:00
- 재정렬 모델: BAAI/bge-reranker-v2-m3
- 모델 revision: unresolved
- 실행 장치: cuda:0
- 평가 문항: 16개
- 후보 청크: 질문당 최대 100개
- 기존 검색 최소 점수: 0.2
- 비교 방식: 동일한 pgvector 후보를 기존 순서와 Cross-Encoder 순서로 정렬한 뒤 기사 중복 제거
- DB에 없는 정답 URL이 있어도 해당 문항을 지표 분모에서 제외하지 않음

## 검색 성능 비교표

| 지표 | 적용 전 | 적용 후 | 변화(후-전) |
| --- | ---: | ---: | ---: |
| Hit@1 | 0.9375 | 1.0000 | +0.0625 |
| Hit@3 | 1.0000 | 1.0000 | +0.0000 |
| Hit@5 | 1.0000 | 1.0000 | +0.0000 |
| Hit@10 | 1.0000 | 1.0000 | +0.0000 |
| MRR@10 | 0.9688 | 1.0000 | +0.0312 |

## 처리 시간

- 기존 검색 평균: 5680.5 ms
- 재정렬 평균: 7738.2 ms
- 모델 최초 적재 시간은 `reranker_load_ms`에 별도 기록하며 위 평균에 포함하지 않음

## 문항별 첫 정답 기사 순위

순위 변화는 양수일 때 정답이 위로 이동한 것이다.

| 문항 | 적용 전 | 적용 후 | 순위 변화 | 상태 |
| --- | ---: | ---: | ---: | --- |
| Q01 | 1 | 1 | 0 | both_ranked |
| Q02 | 1 | 1 | 0 | both_ranked |
| Q03 | 1 | 1 | 0 | both_ranked |
| Q04 | 1 | 1 | 0 | both_ranked |
| Q05 | 1 | 1 | 0 | both_ranked |
| Q06 | 1 | 1 | 0 | both_ranked |
| Q07 | 2 | 1 | 1 | both_ranked |
| Q08 | 1 | 1 | 0 | both_ranked |
| Q09 | 1 | 1 | 0 | both_ranked |
| Q10 | 1 | 1 | 0 | both_ranked |
| Q11 | 1 | 1 | 0 | both_ranked |
| Q12 | 1 | 1 | 0 | both_ranked |
| Q13 | 1 | 1 | 0 | both_ranked |
| Q14 | 1 | 1 | 0 | both_ranked |
| Q15 | 1 | 1 | 0 | both_ranked |
| Q16 | 1 | 1 | 0 | both_ranked |

## DB 정답 누락 확인

모든 정답 URL이 평가 시점의 검색 대상 DB에 존재했다.

원시 순위는 `reranking_rankings.jsonl`, 문항별 수치는 `reranking_detail.csv`에 저장했다.
