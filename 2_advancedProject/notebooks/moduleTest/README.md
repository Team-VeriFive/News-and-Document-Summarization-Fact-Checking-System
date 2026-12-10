# VeriFive 모듈화

기준 원본: `DB_연결_테스트 (1).ipynb` (2026-12-08 업로드, 37개 셀).

## 실행 (기존 Colab 환경)

1. GitHub 연동된 작업 폴더에 `verifive/`와 `run.ipynb`를 같은 위치에 둡니다.
2. Colab에서 해당 폴더를 작업 디렉터리로 설정하고 `run.ipynb`를 엽니다.
3. 원본 패키지 설치 셀 → 생성기 적재 셀 → 서비스 실행 셀 순서로 실행합니다. ngrok 토큰 복구 셀은 필요한 경우에만 실행합니다.
4. 기존 Colab Secrets 설정을 그대로 사용합니다. UI·서버 실행을 다시 시작할 경우 적재 셀을 반복하지 않고 서비스 실행 셀만 실행합니다.

## 분리 위치

| 원본 CELL 표기 | 분리 파일 |
|---|---|
| 1 | `run.ipynb` (원본 설치 셀 유지) |
| 2 | `common.py`, `models.py` |
| 3 | `config.py` |
| 4, 5, 8, 9 | `collector.py` |
| 6, 7 | `preprocessor.py` |
| DB 연결 클래스·접속 설정 두 셀 | `connection.py` |
| 10, 12 | `embedder.py` |
| 11 | `chunker.py` |
| 13 | `store.py` |
| 14 | `loader.py` |
| 15 | `vector_search.py` |
| 16, 17 | `prompts.py` |
| 18 | `validator.py` |
| 19, 20 | `generator.py` |
| 21 | `repository.py`, `pipeline.py` |
| 22 | `github.py` (기존 주석 처리 코드 그대로) |
| 23 | `ui.py`, `api.py`, `generator.py`, `main.py` |
| 23-1, 23-2, 23-3 | `run.ipynb` (원본 복구 셀 유지) |

## 모듈 연결에 필요한 변경만 적용

- 각 모듈의 의존성을 명시적 상대 import로 연결. 기존 CELL 2의 import·환경 설정은 `common.py`에 그대로 유지. 이후 셀의 지연 타입 힌트 동작을 유지하도록 각 모듈에 `from __future__ import annotations` 추가.
- `_get_generator()`를 `generator.py`로 이동하고 `pipeline.py`와 `api.py`에서 같은 함수를 import. 기존 생성기 적재 실행문을 `load_generator()`에 배치하고 모듈의 `generator`를 공유.
- `api.initialize()`를 추가하여 기존 작업 큐·파이프라인·벡터 검색 객체·스냅샷 초기화 실행문을 이동. 기존 `globals()` 기반 재사용 코드는 API 모듈 범위에서 유지. 외부 노트북의 임의 전역 변수는 이제 API 모듈에 명시적으로 설정해야 함.
- `main.run()`에 기존 서버·ngrok·워커 실행문을 이동하고 `api.initialize()` 호출 및 필요한 import 추가. 기존 `server` 재사용 참조를 위해 `global server` 선언.
- 노트북 전용 설치·토큰 복구 명령은 실행 노트북에 그대로 유지. 기존 마크다운도 보존. 패키지 인식용 빈 `__init__.py` 추가. 이전 실행 출력은 복사하지 않음.

## 검증

- 원본 코드 셀의 모든 소스 행을 분리 대상으로 반영. 원본 함수·클래스 66개의 AST 일치, Python 주석 토큰 전체 일치, HTML 문자열 전체 일치 확인.
- 21개 Python 파일 문법 검사 통과.
- 외부 의존성을 모의 객체로 대체하여 모듈 import, DB 연결 객체 공유, RAG 생성기 공유, API 초기화 및 재초기화, 일반 검색·DB 전용 검색·일반 LLM 비교·답변 생성·판정·스냅샷·API 상태·서버 실행/종료 연결 확인.
- 실제 Colab GPU, Neon, 네이버 API, ngrok 연결 및 실제 모델 추론은 실행하지 않음. 원본 동작의 오류 수정, 검색 고도화, Docker 변경은 수행하지 않음.
