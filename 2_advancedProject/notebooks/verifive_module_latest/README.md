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
