# 심화 도전 4 — 서비스 운영 모니터링

현재 2-2 통합 FastAPI 서비스의 요청 상태, 응답 시간, 오류를 수집하고 `/monitoring` 대시보드로 확인하는 기능입니다. 기존 답변 생성 흐름은 유지하면서 `evaluation.service_metrics`에 완료 요청을 기록합니다.

## 수집 지표

| 구분 | 지표 |
| --- | --- |
| 요청 | 완료 요청 수, 성공 수, 오류 수, 오류율, 현재 처리 중인 요청 수 |
| 시간 | 전체·생성·검색 시간의 평균, p50, p95, 최댓값(ms) |
| 결과 | 출처 수, 근거 부족 여부, 후속 질문 여부, 모델명 |
| 오류 | 실패 단계와 예외 유형 |

전체 시간은 작업 시작부터 완료까지이며 생성 시간은 기존 서비스가 반환하는 `generation_ms`입니다. 검색 시간은 현재 `VectorSearchManager.search()` 호출을 감싸 측정합니다. 재정렬 어댑터가 연결된 경우 검색과 Cross-Encoder 재정렬을 합한 시간입니다. 되묻기 응답처럼 검색이나 생성이 없는 요청은 해당 시간을 0 또는 값 없음으로 구분해 기록합니다.

**질문 원문, 답변 원문, 기사 본문, DB 접속 정보, 원본 오류 메시지는 수집하지 않습니다.** 오류는 단계와 예외 클래스명만 남깁니다.

## 파일

| 경로 | 역할 |
| --- | --- |
| `monitoring/store.py` | 스레드 안전한 인메모리 집계와 Neon 저장소 |
| `monitoring/runtime.py` | 기존 작업 상태·검색 호출 계측과 FastAPI 라우트 |
| `dashboard.html` | 5초 자동 갱신 대시보드 |
| `schema.sql` | `evaluation.service_metrics` 테이블·인덱스 |
| `tests/test_monitoring.py` | 집계, 오류 분류, 원문 미수집, DB 실패 격리 테스트 |

## 서비스 연결

2-2의 `followup/notebook_integration.py`가 최신 서비스 노트북을 메모리에서 통합할 때 다음을 연결합니다.

```python
service_monitor = ServiceMonitor(
    store=MetricsStore(),
    repository=NeonMetricsRepository(DATABASE),
)
service_monitor.initialize_storage()
service_monitor.instrument(globals())
service_monitor.register_routes(app, dashboard_html)
```

기존 `_set`과 검색 메서드를 감싸므로 작업 큐와 답변 함수의 반환 계약을 바꾸지 않습니다. 중첩된 `search()`/`search_db()` 호출은 한 번만 측정합니다.

## 확인 URL

같은 ngrok 주소에서 아래 경로를 사용합니다.

- `/monitoring`: 운영 대시보드
- `/api/monitoring/summary`: 누적 요약과 Neon 저장 상태
- `/api/monitoring/recent?limit=50`: 최근 완료 요청 50개, `limit`은 1~200

## Neon 저장과 장애 처리

통합 실행 시 `evaluation.service_metrics`를 먼저 조회하고, 기존 테이블이 있으면 DDL을 실행하지 않습니다. 테이블이 없을 때만 `schema.sql`을 적용합니다. 완료 이벤트는 같은 테이블에 한 행씩 저장하며 대시보드의 현재 집계는 실행 중인 서비스 프로세스의 메모리를 사용합니다.

Neon 테이블 생성 권한이 없거나 기록에 실패하는 경우에도 **답변 서비스는 중단하지 않습니다.** 대신 대시보드 상단에 `Neon 기록 이상 · 메모리만 표시`와 예외 유형을 표시합니다. 이 상태를 정상 영속 기록으로 간주하지 않으며, DB 소유자 권한으로 `schema.sql`을 적용한 뒤 다시 확인해야 합니다.

## 완료 시각 표시

Neon과 API에는 완료 시각을 기존과 동일하게 UTC ISO 8601 값으로 저장·제공합니다. 대시보드에서만 `Asia/Seoul`로 변환해 `완료 시각(UTC+9)` 열에 `YYYY-MM-DD HH:mm:ss` 형식으로 표시하므로 저장 데이터의 시간대나 기존 지표 계산은 바뀌지 않습니다.

커밋 `94e4820`의 실제 L4 서비스와 Chrome 화면에서 기존 `2026-12-17 08:26:24`가 `2026-12-17 17:26:24`로 표시되는 등 세 성공 요청의 9시간 변환을 확인했습니다. 관찰 결과와 화면 증거는 `results/colab_l4_261217_final/ui_timezone_verification.json`, `ui-monitoring-kst-l4.jpg`에 보관합니다.

## 자동 테스트

이 디렉터리에서 실행합니다.

```bash
python -m unittest discover -s tests -v
node --test tests/test_dashboard.js
```

2026-12-17 작업본에서 Python 7개와 대시보드 JavaScript 2개 테스트가 통과했습니다. JavaScript 테스트는 UTC 자정이 UTC+9 오전 9시로 변환되는지와 누락·잘못된 날짜 처리까지 확인합니다. 실제 Neon 쓰기와 L4 응답 시간은 아래 Colab 실측으로 확인하며 단위 테스트 통과를 실측으로 대체하지 않습니다.

## 2026-12-16 L4·Neon 실측

2-2 통합 서비스에서 실제 요청 3건을 실행해 성공 3건, 오류 0건, 처리 중 0건을 확인했습니다. 평균 전체 시간은 21,489.733ms, 생성 시간은 8,999.997ms, 검색 시간은 4,756.554ms였습니다. `/api/monitoring/summary`의 저장 상태는 `backend=Neon evaluation.service_metrics`, `ready=true`, `error_type=null`이었습니다.

Neon에서 세 job의 실제 행을 SELECT해 전체·생성·검색 시간과 후속 질문 플래그가 서비스 응답 및 요약과 일치함을 확인했습니다. 기존 테이블을 사용하는 계정에서는 DDL 없이 조회와 INSERT만 수행했습니다. 원시 결과는 저장소 루트 `results/colab_l4_261216/`에 보관합니다.

## 현재 한계

- 프로세스를 재시작하면 대시보드의 누적 집계와 처리 중 상태는 초기화됩니다. Neon의 과거 행을 다시 읽어 집계하지는 않습니다.
- 여러 워커로 확장하면 프로세스별 메모리 집계가 분산되므로 중앙 집계 저장소가 필요합니다.
- 3-3 최종 통합·배포 및 Docker 변경 범위에는 포함하지 않습니다.
