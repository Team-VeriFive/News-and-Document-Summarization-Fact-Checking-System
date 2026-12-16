# VeriFive 모듈화 (verifive_module_v1)

기준 원본: `2_advancedProject/notebooks/진짜_최종_제출(서비스배포용).ipynb` (LKHbranch 커밋 `9aa0049`, 43개 셀).

원본과 달라진 내용 전체는 `VeriFive_모듈화_전체_변경내역.md`에 있습니다.

## 실행 (Colab GPU 런타임)

1. 내 Drive의 `secrets/.env`에 API 키·DB 접속 정보를 둡니다. (키 목록은 저장소의 `.env.example`)
2. `run.ipynb`를 Colab에서 열고 위에서부터 순서대로 실행합니다.
   - 셀 2 설치: 패키지 설치 후 `verifive` 모듈을 GitHub **main** 브랜치에서 설치합니다. (`pyproject.toml` 사용)
   - 셀 3 환경 준비: Drive 마운트, `.env` 읽기.
   - 셀 4 조립: 생성기(vLLM)·임베딩 모델 적재, 설정 ID 확인, 객체 연결 (`app.build_services()`).
   - 셀 5 서버 실행: uvicorn 서버 + ngrok 주소 출력 (`app.serve(services)`). 계속 실행 상태로 둡니다.
3. 서버를 다시 시작할 때는 셀 5만 다시 실행합니다. 청킹·임베딩 설정을 바꾸면 셀 4부터 다시 실행합니다.
4. 셀 4에서 "등록되지 않은 설정입니다" 오류가 나면, 개발자 계정으로 셀 7(새 설정 등록)을 실행한 뒤 셀 4를 다시 실행합니다.
5. ngrok 토큰 중복 오류가 나면 셀 9~11(CELL 23-1~3)을 순서대로 실행합니다.

※ `verifive_module_v1` 폴더가 main 브랜치에 올라가 있어야 셀 2의 설치가 됩니다.

## 분리 위치

| 원본 CELL 표기 | 분리 파일 |
|---|---|
| 1 | `run.ipynb` 셀 2 |
| 2 | `domain.py` (`Article`), `run.ipynb` 셀 3 (Drive·.env). import는 쓰는 파일마다 |
| 3 | `collect/extractor.py`, `collect/naver_api.py`, `collect/validator.py`, `settings.py` (`RelatedNewsConfig`) |
| 4 | `collect/naver_api.py` |
| 5 | `collect/extractor.py` |
| 6 | `collect/cleaner.py` |
| 7 | `collect/validator.py` |
| 8, 9 | `collect/naver_source.py` |
| DB 연결 클래스 셀 (번호 없음) | `db/connection.py` |
| DB 연결 객체·설정 ID 셀 (번호 없음) | `app.py`, `db/config_registry.py` |
| 10 | `indexing/model.py` |
| 11 | `settings.py` (`ChunkConfig`), `indexing/chunker.py`, `indexing/model.py` |
| 12 | `settings.py` (`EmbeddingConfig`), `indexing/embedder.py`, `indexing/model.py`, `db/config_registry.py` |
| 13 | `db/article_store.py`, `db/_time.py` |
| 14 | `db/article_store.py` |
| 15 | `search/vector.py` |
| 키워드 검색 셀 (번호 없음) | `search/keyword.py` |
| 하이브리드 검색 셀 (번호 없음) | `search/hybrid.py` |
| 16 | `settings.py` (`GenerationConfig`), `rag/prompts.py`, `domain.py` (인용 정규식) |
| 17 | `rag/sources.py` |
| 18 | `rag/checks.py` |
| 19 | `rag/generator.py` |
| 20 | `app.py` |
| 21 | `domain.py`, `interfaces.py`, `collect/naver_source.py`, `pipeline/evidence.py`, `db/article_store.py` |
| 22 | 옮기지 않음 (GitHub 연동, 범위 제외) |
| 23 | `api/routes.py`, `api/jobs.py`, `api/payload.py`, `api/static/index.html`, `pipeline/answer.py`, `rag/verdict.py`, `rag/prompts.py`, `settings.py` (`AskConfig`), `app.py` |
| 23-1, 23-2, 23-3 | `run.ipynb` 셀 9~11 (원문 그대로) |

옮기지 않은 것: 브리핑 코드(CELL 3·5·8의 `KOREA_*`, `extract_from_korea_briefing`, `list_korea_briefing_urls`, `collect_korea_briefings`), `save_articles_csv`(CELL 8), GitHub 연동 셀(CELL 22), 주석 처리된 옛 코드.

## 원본과 크게 다른 점 (자세한 내용은 변경내역)

- 원본의 셀 단위 코드를 기능별 폴더(`collect`, `db`, `indexing`, `search`, `rag`, `pipeline`, `api`)로 나누고, 새 클래스·함수를 만들었습니다. (`ConfigRegistry`, `PostgresArticleStore`, `AnswerService`, `JobManager`, `ClaimJudge`, `ModelProfile`, 설정 dataclass 등)
- 원본의 전역 변수·`globals()` 재사용을 없애고, 객체 생성과 연결을 `app.py`의 `build_services()`에 모았습니다.
- 이름·인자·반환값·예외·주석이 원본과 다른 곳이 많습니다. 원본 이름으로 되돌리는 작업은 아직 하지 않았습니다.

## 검증

- 로컬: `python -m unittest discover -s tests -t .` → 94개 실행, 통과 (bs4·fastapi가 없어 2개 건너뜀). 모든 `.py` 파일 문법 검사 통과.
- 원본 대비 비교: 원본 정의 178개(함수·클래스·메서드·중첩 함수·셀 최상위 대입문) 중 AST 동일 46개, AST 다름 83개, 형태를 바꿔 옮김 37개, 삭제 1개, 옮기지 않음 11개.
- 실제 Colab GPU, Neon, 네이버 API, ngrok 연결 및 실제 모델 추론은 이 폴더 코드로 실행하지 않았습니다.
