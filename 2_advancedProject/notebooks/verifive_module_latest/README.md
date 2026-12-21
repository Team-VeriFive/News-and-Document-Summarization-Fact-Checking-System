# VeriFive 모듈화

기준 원본: `2_advancedProject/notebooks/진짜_최종_제출(서비스배포용).ipynb` (2026-12-15, 43개 셀).

## 실행 (Colab GPU 런타임)

1. 이 폴더가 GitHub **main** 브랜치에 올라가 있어야 합니다. `run.ipynb` 1번 셀이 main에서 `verifive`를 설치합니다.
2. Colab에서 `run.ipynb`를 열고 위에서부터 순서대로 실행합니다.
   - 1번 셀: 패키지 설치 + `verifive` 설치
   - 2번 셀: Drive 마운트, `MyDrive/secrets/.env` 읽기, 실행 환경 설정
   - 3번 셀: 생성기(vLLM) 적재 `load_generator()`
   - 4번 셀: 서버 실행 `run_server()` → 출력된 ngrok 주소로 접속
3. `.env`는 기존 서비스 노트북과 같은 것을 씁니다 (키 목록은 [노트북 README](../README.md)).
4. ngrok 토큰 오류가 나면 맨 아래 복구 셀을 1, 2, 3 순서로 실행합니다.

## 분리 위치

| 원본 CELL 표기 | 분리 파일 |
|---|---|
| 1 | `run.ipynb` (원본 설치 셀 + `verifive` 설치) |
| 2 | `run.ipynb` (Drive·.env·환경 변수), `verifive/article.py` (Article) |
| 3 | `verifive/collect/config.py` |
| 4 | `verifive/collect/keywords.py` |
| 5 | `verifive/collect/extract.py` |
| 6 | `verifive/collect/clean.py` |
| 7 | `verifive/collect/validate.py` |
| 8 | `verifive/collect/related.py` |
| 9 | `verifive/collect/collect.py` |
| DB 연결 클래스·접속 설정 두 셀 | `verifive/database/connection.py` (설정 ID 전역은 `embedding/embedder.py`) |
| 10 | `verifive/embedding/model.py` |
| 11 | `verifive/embedding/chunker.py` |
| 12 | `verifive/embedding/embedder.py` |
| 13 | `verifive/storage/store.py` |
| 14 | `verifive/storage/loader.py` |
| 15 | `verifive/search/vector.py` |
| 키워드 검색 셀 (bm25 설치 셀은 `run.ipynb` 1번 셀에 합침) | `verifive/search/keyword.py` |
| 하이브리드검색 셀 | `verifive/search/hybrid.py` |
| 16 | `verifive/rag/settings.py` |
| 17 | `verifive/rag/sources.py` |
| 18 | `verifive/rag/checks.py` |
| 19, 20 | `verifive/rag/generator.py` (CELL 20 실행부는 `load_generator()`) |
| 21 | `verifive/pipeline/pipeline.py` |
| 22 (GitHub 연동) | 옮기지 않음 |
| 23 | `verifive/service/server.py` (실행부는 `run_server()`), `verifive/service/index.html` (HTML), `_get_generator()`는 `verifive/rag/generator.py` |
| 23-1, 23-2, 23-3 | `run.ipynb` (원본 복구 셀 유지) |

폴더 사이의 관계와 처리 흐름은 [docs/아키텍처.md](docs/아키텍처.md)를 봅니다.

## 모듈 연결에 필요한 변경만 적용

- 파일마다 쓰는 것만 import합니다. 전역 변수(`DATABASE`, `CHUNK_CONFIG`, `generator` 등)는 이름 그대로 두고, 정의된 파일에서 import합니다.
- CELL 20 실행문은 `load_generator()`로, cell 23 실행문(파이프라인 조립·서버·ngrok·워커)은 `run_server()`로 감쌌습니다. import만으로 GPU 적재나 서버 실행이 시작되지 않습니다.
- `NaverNewsSource`는 `globals()` 대신 `rag`의 `_get_generator()`를 import해서 씁니다.
- `VectorStoreManager.save()`는 설정 ID를 `embedder.CHUNK_CONFIG_ID`처럼 모듈 이름을 붙여 읽습니다. `check_config_ids()`가 나중에 바꾼 값을 읽기 위해서입니다.
- `RAGGenerator._load()`, `_generate()` → `load()`, `generate()` (밖에서 부르는 메서드라 공개 이름으로 바꿈).
- HTML 문자열은 `service/index.html`로 분리했습니다. 내용은 같습니다.
- 각 폴더의 `__init__.py`에 다른 폴더에서 쓰는 이름만 내보냅니다 (`__all__`).
- `pyproject.toml`로 `verifive`를 패키지로 설치합니다 (moduleTest와 같은 방식, `index.html` 포함).
- 옮기지 않은 것: 브리핑 수집 코드(`KOREA_MIN_BODY_CHARS`만 유지), `save_articles_csv`, cell 22, 주석으로 남아 있던 옛 코드.

## 검증

- 원본 코드 셀의 비공백 행을 결과 파일과 모두 대조했습니다. 옮긴 행, 빠진 행, 추가된 행, 옮기지 않은 행을 원문 그대로 [VeriFive_모듈화_전체_변경내역.md](VeriFive_모듈화_전체_변경내역.md)에 적었습니다.
- 원본 함수·클래스·메서드·중첩 함수 115개의 AST를 비교했습니다. 98개는 같고, 8개는 `_load`/`_generate` 이름 변경 외에 같습니다. 5개는 위 변경 때문에 다르고, 4개는 브리핑·CSV 코드라 옮기지 않았습니다.
- HTML 문자열이 같은 것을 확인했습니다.
- Python 파일 전부 문법 검사를 통과했고, 폴더 사이 import 연결을 확인했습니다. `pyproject.toml` 패키지 빌드도 확인했습니다.
- 실제 Colab GPU, Neon, 네이버 API, ngrok 연결과 실제 모델 추론은 아직 실행하지 않았습니다.

## 2026-12-20 업데이트

이 절은 위 내용보다 우선합니다. 기준 원본이 2026-12-18 노트북(47개 셀, 커밋 b057a22)으로 바뀌었습니다. 자세한 내용은 [업데이트 로그](../업데이트%20로그/2026-12-20_모듈화_업데이트_로그.md)를 봅니다.

### 실행

- 1번 셀 설치 목록에 `psycopg-pool`이 추가되었습니다 (DB 연결 풀).
- ngrok 복구 셀(CELL 23-1~3)은 `run.ipynb`에서 지웠습니다. 위 "실행" 4번은 해당하지 않습니다.
- `.env` 읽기는 그대로입니다 (`MyDrive/secrets/.env`).

### 분리 위치 추가·변경

| 원본 셀 | 분리 파일 |
|---|---|
| 셀 26 `EvidenceSearchManager` (기사·브리핑 검색 결과 합치기) | `verifive/search/evidence.py` (새 파일) |
| cell 23의 `ASK_CONFIG` | `verifive/search/evidence.py` (`server.py`가 import, 순환 import를 피하기 위함) |
| cell 23의 대화기록 (`save_answer`, `list_history`, `get_history_item`, `/api/history`) | `verifive/service/server.py` |
| cell 23 HTML의 대화기록 탭 | `verifive/service/index.html` |
| CELL 23-1, 23-2, 23-3 | 옮기지 않음 (노트북에서도 주석 처리) |

### 바뀐 동작

- 답변 근거 검색이 `VectorSearchManager.search()`에서 `EvidenceSearchManager.search(text, info["article_ids"])`로 바뀌었습니다. 기사는 하이브리드 검색(벡터는 DB 전체, 키워드는 이번 질문의 수집 기사)으로 찾고, 브리핑은 벡터 검색으로 찾아 합칩니다.
- 키워드·하이브리드 검색이 서비스에 연결되었습니다.
- 질문과 답변이 `evaluation.questions`에 저장되고, 화면의 "대화기록" 탭에서 다시 볼 수 있습니다.
- DB 연결은 연결 풀을 씁니다. DB 전체 벡터 검색은 HNSW 인덱스 쿼리를 씁니다.

### 옮기지 않은 것 (추가)

- 노트북에 주석으로 남은 옛 코드 (기존 `index.html`의 `compareDb`·`dbBox` 주석 코드도 지움)
- `.env.example` 읽기, `uuid6` 설치, `uuid7`·`dict_row` import

### 검증

- 바뀐·추가된 함수·클래스 21개를 노트북과 AST 비교해 모두 같았습니다. `index.html`은 지운 주석 코드 줄만 다릅니다.
- 문법 검사, import 연결, 패키지 빌드(`.py` 33개, `index.html` 포함)를 확인했습니다.
- Colab·Neon 실제 실행은 아직 하지 않았습니다.

## 2026-12-21 업데이트

이 절은 위 내용보다 우선합니다. 기준 원본은 커밋 32c65b7의 노트북(47개 셀)입니다. 자세한 내용은 [업데이트 로그](../업데이트%20로그/2026-12-21_모듈화_업데이트_로그.md)를 봅니다.

### 실행

`run.ipynb` 셀 순서: 1. 패키지 설치 → 2. Drive·.env → 3. 생성기 적재 → **4. 정부 브리핑 수집 (`run_briefing_update()`)** → 5. 서버 실행

4번 셀은 노트북 셀 39(함수 실행 부분)와 같습니다. 새 정부 브리핑을 받아 개발자 계정으로 `press_briefings`에 저장하고, 실패해도 다음 셀로 넘어갑니다.

### 분리 위치 추가

| 원본 셀 | 분리 파일 |
|---|---|
| CELL 3의 `KOREA_*` 설정 | `verifive/collect/config.py` |
| CELL 5의 `extract_from_korea_briefing` | `verifive/collect/extract.py` |
| CELL 8의 `list_korea_briefing_urls`, `collect_korea_briefings`, `save_articles_csv` | `verifive/collect/related.py` |
| 셀 38 정부 브리핑 수집 함수 | `verifive/briefing/briefing.py` (새 폴더) |
| 셀 39 함수 실행 부분 | `verifive/briefing/briefing.py`의 `run_briefing_update()`, 호출은 `run.ipynb` 4번 셀 |
| 셀 40 스케줄러 (주석) | `verifive/briefing/briefing.py` 끝 (주석 그대로) |

### 그 밖의 변경
- `EvidencePipeline.ingest()`에 `known_article_ids` 인자를 추가했습니다(노트북 CELL 21과 같음).
- 팀원이 단 설명 주석을 옮겼습니다. `collect.py` 첫 줄 제목을 지우고 `connection.py`에 `import psycopg`를 넣어 노트북과 같게 했습니다.

### 검증
노트북 전체와 AST로 비교했습니다. 다른 곳은 이미 정한 차이와 `briefing.py`의 두 가지(설정 ID를 `embedder.`로 읽음, `scheduler()` 안의 `_job_queue` import)뿐입니다. 문법 검사, import 연결, 패키지 빌드(`.py` 35개)를 확인했습니다. Colab 실행은 아직 하지 않았습니다.
