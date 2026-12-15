# VeriFive — 원본 대비 Python 모듈화 전체 변경 내역 (verifive_module_v1)

## 0. 비교 기준과 범위

- 원본: `2_advancedProject/notebooks/진짜_최종_제출(서비스배포용).ipynb` (LKHbranch 커밋 `9aa0049`, 43개 셀). SHA-256: `9a06fed44eb20cc95b06696978eb5a2887bf069e0030c6a30fe54d33296af167`.
- 결과: `2_advancedProject/notebooks/verifive_module_v1/` — `run.ipynb`(11개 셀), `pyproject.toml`, `verifive/**/*.py` 38개, `verifive/api/static/index.html`, `tests/`, `docs/`.
- 비교 방향: 원본 → 모듈. 셀 번호는 파일 내 실제 순번(마크다운 포함, 1부터)과 기존 주석의 CELL 번호를 구분한다. 줄 번호는 각 셀 또는 각 .py 파일 첫 줄부터 1로 센다.
- 원본 노트북은 변경하지 않았다. 이 문서 작성 중 GPU·Neon·네이버 API·ngrok 실연동은 실행하지 않았다.

## 1. 전체 결과 요약

- 원본 셀 43개 → 실행 노트북 11개 셀 + Python 파일 38개(빈 `__init__.py` 포함) + `index.html` + `pyproject.toml` + README.md.
- 원본 정의 178개(함수·클래스·메서드·중첩 함수·셀 최상위 대입문): AST 동일 46개, AST 다름 83개, 형태를 바꿔 옮김(전역 → 인자·속성, 상수 → dataclass 필드, 클래스 합침 등) 37개, 삭제 1개(`_get_generator`), 옮기지 않음 11개(브리핑 10개, `save_articles_csv`).
- 노트북에 없던 새 정의: 3-1절 표 참고 (클래스·함수·상수·`__all__` 등).
- 원본 주석 중 모듈로 옮기지 않은 줄: 880줄 (`docs/노트북_대비_차이_부록2_빠진주석.txt`).
- 기능이 달라진 곳이 있다. 4.1절(동작이 달라질 수 있는 변경)에 모두 적었다.
- 원본 이름으로 되돌리는 작업은 아직 하지 않았다. 이 문서는 현재 코드 기준이다.

## 2. 셀 단위 전체 대응표

| 원본 실제 순번 | 원본 CELL | 원본 줄 수 | 결과 위치 | 변화 |
|---:|---|---:|---|---|
| 1 | CELL 1 | 10 | `run.ipynb` 셀 2 (머리 주석 바꿈, 옛 `%pip` 주석 삭제, 모듈 설치 줄 추가) |  |
| 2 | CELL 2 | 63 | `domain.py` | import는 쓰는 파일로 흩음. Drive·.env는 `run.ipynb` 셀 3. `Article`은 `domain.py`. |
| 3 | CELL 3 | 47 | `collect/extractor.py`<br>`collect/naver_api.py`<br>`settings.py`<br>`collect/validator.py` | 설정 상수 이동, dict 설정은 `RelatedNewsConfig`로. 브리핑 상수 제외. |
| 4 | CELL 4 | 152 | `collect/naver_api.py` | 정의 10개 중 AST 동일 2개 |
| 5 | CELL 5 | 128 | `collect/extractor.py` | 정의 7개 중 AST 동일 0개 |
| 6 | CELL 6 | 148 | `collect/cleaner.py` | 정의 14개 중 AST 동일 12개 |
| 7 | CELL 7 | 15 | `collect/validator.py` | 정의 2개 중 AST 동일 1개 |
| 8 | CELL 8 | 151 | `collect/naver_source.py` | 정의 5개 중 AST 동일 1개 |
| 9 | CELL 9 | 18 | `collect/naver_source.py` | 정의 1개 중 AST 동일 0개 |
| 10 | Markdown | 2 | 옮기지 않음 |  |
| 11 | 번호 없음 | 22 | `db/connection.py` | 정의 3개 중 AST 동일 1개 |
| 12 | 번호 없음 | 21 | `app.py`<br>`db/config_registry.py` | 연결 객체·설정 ID 전역을 없애고 `app.py`·`ConfigRegistry`로 옮김. |
| 13 | CELL 10 | 10 | `indexing/model.py` | 정의 1개 중 AST 동일 0개 |
| 14 | CELL 11 | 335 | `settings.py`<br>`indexing/model.py`<br>`indexing/chunker.py`<br>`app.py` | `ClassVar`·`read_model`을 `ModelProfile`·`read_model_profile`로 옮김. `ChunkConfig`는 `frozen=True`. |
| 15 | CELL 12 | 223 | `settings.py`<br>`indexing/model.py`<br>`indexing/embedder.py`<br>`app.py`<br>`db/config_registry.py` | 설정 확인·등록 함수를 `ConfigRegistry`로 옮김. `EmbeddingConfig`는 `frozen=True`. |
| 16 | CELL 13 | 150 | `db/article_store.py` | `VectorStoreManager` → `PostgresArticleStore`. SQL을 메서드 밖 상수로, 시간 변환을 `db/_time.py`로. |
| 17 | CELL 14 | 62 | `db/article_store.py` | `VectorLoadManager` → `PostgresArticleStore`에 합침. |
| 18 | Markdown | 1 | 옮기지 않음 |  |
| 19 | CELL 15 | 183 | `search/vector.py` | 정의 3개 중 AST 동일 0개 |
| 20 | Markdown | 1 | 옮기지 않음 |  |
| 21 | 번호 없음 | 1 | `run.ipynb` 셀 2 (같은 `%pip` 줄을 설치 셀 끝에 둠) |  |
| 22 | Markdown | 1 | 옮기지 않음 |  |
| 23 | 번호 없음 | 65 | `search/keyword.py` | 정의 4개 중 AST 동일 1개 |
| 24 | Markdown | 1 | 옮기지 않음 |  |
| 25 | 번호 없음 | 60 | `search/hybrid.py` | 정의 3개 중 AST 동일 0개 |
| 26 | Markdown | 1 | 옮기지 않음 |  |
| 27 | Markdown | 7 | 옮기지 않음 |  |
| 28 | CELL 16 | 94 | `settings.py`<br>`rag/prompts.py`<br>`domain.py` | 모델 설정 상수를 `GenerationConfig`로. 프롬프트·정규식은 `rag/prompts.py`, 인용 정규식은 `domain.py`. |
| 29 | CELL 17 | 131 | `rag/sources.py` | 정의 5개 중 AST 동일 2개 |
| 30 | CELL 18 | 66 | `rag/checks.py` | 정의 3개 중 AST 동일 0개 |
| 31 | CELL 19 | 180 | `rag/generator.py` | `_load`/`_generate` → `load`/`generate`, 속성 비공개, 인자 `(config, backend)`. |
| 32 | Markdown | 1 | 옮기지 않음 |  |
| 33 | CELL 20 | 23 | `app.py` | 생성기 적재를 `app.py` `build_services()`로. `_fileno_fallback`은 `configure_runtime()`에 합침. |
| 34 | Markdown | 2 | 옮기지 않음 |  |
| 35 | CELL 21 | 221 | `domain.py`<br>`interfaces.py`<br>`collect/naver_source.py`<br>`pipeline/evidence.py`<br>`db/article_store.py` | `VectorRepository`를 `PostgresArticleStore`에 합침. 공개 속성을 비공개로. |
| 36 | Markdown | 1 | 옮기지 않음 |  |
| 37 | CELL 22 | 39 | 옮기지 않음 (GitHub 연동 셀, 범위 제외) |  |
| 38 | CELL 23 | 1016 | `api/routes.py`<br>`settings.py`<br>`api/static/index.html`<br>`api/jobs.py`<br>`pipeline/answer.py`<br>`api/payload.py`<br>`app.py`<br>`rag/prompts.py`<br>`rag/verdict.py` | HTML은 파일로, API는 `api/routes.py`, 작업 큐는 `api/jobs.py`, 답변 처리는 `pipeline/answer.py`, 판정은 `rag/verdict.py`, 서버 실행은 `app.py`. |
| 39 | Markdown | 3 | 옮기지 않음 |  |
| 40 | Markdown | 2 | `run.ipynb` 셀 8 (문구 바꿈: "## 중복 토큰 에러 시 실행") |  |
| 41 | CELL 23-1 | 2 | `run.ipynb` 셀 9 (원문 동일) |  |
| 42 | CELL 23-2 | 2 | `run.ipynb` 셀 10 (원문 동일) |  |
| 43 | CELL 23-3 | 2 | `run.ipynb` 셀 11 (원문 동일) |  |

※ 원본 실제 순번은 마크다운 셀을 포함해 1부터 센 번호다. `docs/노트북_대비_차이_부록*.txt`의 `cellNN`은 0부터 센 번호다 (cellNN + 1 = 실제 순번).

## 3. 함수·클래스 단위 전수 대응표

함수·클래스·메서드·중첩 함수와 셀 최상위 대입문(상수·전역 변수)까지 포함한다. AST 동일은 정의·인자·실행문·리터럴·데코레이터가 같다는 뜻이고, docstring이 다르면 AST 다름이다. 다른 내용은 `docs/노트북_대비_차이_부록1_함수별차이.txt`에 줄 단위로 있다.


### CELL 2 (실제 셀 2)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `ENV_PATH` | 38–38 | `run.ipynb` 셀 3 | 실행 노트북으로 옮김 |
| `Article` | 54–63 | `domain.py:29–39` (`Article`) | AST 다름 |

### CELL 3 (실제 셀 3)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `HEADERS` | 15–17 | `collect/extractor.py:13–15` (`HEADERS`) | AST 동일 |
| `NAVER_BODY_SELECTOR` | 20–20 | `collect/extractor.py:18–18` (`NAVER_BODY_SELECTOR`) | AST 동일 |
| `NAVER_RELATED_API_URL` | 27–27 | `collect/naver_api.py:18–18` (`NAVER_RELATED_API_URL`) | AST 동일 |
| `RELATED_NEWS_CONFIG` | 31–40 | `settings.py` `RelatedNewsConfig` | dict → dataclass 필드 |
| `KOREA_BODY_SELECTOR` | 42–42 | — | 옮기지 않음 (브리핑 코드, 범위 제외) |
| `KOREA_HEADER_SELECTOR` | 43–43 | — | 옮기지 않음 (브리핑 코드, 범위 제외) |
| `KOREA_SITEMAP_URL` | 44–44 | — | 옮기지 않음 (브리핑 코드, 범위 제외) |
| `KOREA_URL_KEYWORD` | 45–45 | — | 옮기지 않음 (브리핑 코드, 범위 제외) |
| `KOREA_REQUEST_INTERVAL` | 46–46 | — | 옮기지 않음 (브리핑 코드, 범위 제외) |
| `KOREA_MIN_BODY_CHARS` | 47–47 | `collect/validator.py:10–10` (`MIN_BODY_CHARS_NON_NEWS`) | AST 다름 |

### CELL 4 (실제 셀 4)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `_QUERY_GEN_SYSTEM_PROMPT` | 4–12 | `collect/naver_api.py:20–28` (`_QUERY_GEN_SYSTEM_PROMPT`) | AST 동일 |
| `_llm_build_queries` | 15–31 | `collect/naver_api.py:31–48` (`_llm_build_queries`) | AST 다름 |
| `build_search_plan` | 34–55 | `collect/naver_api.py:51–73` (`build_search_plan`) | AST 다름 |
| `_RelatedNewsAPIError` | 59–62 | `collect/naver_api.py:76–81` (`RelatedNewsAPIError`) | AST 다름 |
| `_RelatedNewsAPIError.__init__` | 60–62 | `collect/naver_api.py:79–81` (`RelatedNewsAPIError.__init__`) | AST 동일 |
| `_related_normalize_text` | 65–66 | `collect/naver_api.py:84–86` (`normalize_text`) | AST 다름 |
| `_related_search_text` | 70–72 | `collect/naver_api.py:89–92` (`search_text`) | AST 다름 |
| `_related_naver_url` | 76–104 | `collect/naver_api.py:95–124` (`naver_url`) | AST 다름 |
| `_related_api_headers` | 107–118 | `collect/naver_api.py:127–133` (`api_headers`) | AST 다름 |
| `_related_search_api` | 121–152 | `collect/naver_api.py:136–168` (`search_api`) | AST 다름 |

### CELL 5 (실제 셀 5)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `_naver_press` | 5–12 | `collect/extractor.py:21–31` (`_naver_press`) | AST 다름 |
| `_fetch_html` | 16–26 | `collect/extractor.py:34–47` (`_fetch_html`) | AST 다름 |
| `_meta` | 30–33 | `collect/extractor.py:50–55` (`_meta`) | AST 다름 |
| `extract_from_url` | 38–93 | `collect/extractor.py:58–68` (`extract_from_url`) | AST 다름 |
| `_KOREA_DATE` | 95–95 | — | 옮기지 않음 (브리핑 코드, 범위 제외) |
| `_KOREA_HEADER_NOISE` | 96–96 | — | 옮기지 않음 (브리핑 코드, 범위 제외) |
| `extract_from_korea_briefing` | 98–128 | — | 옮기지 않음 (브리핑 코드, 범위 제외) |

### CELL 6 (실제 셀 6)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `PHONE_PATTERN` | 9–9 | `collect/cleaner.py:10–10` (`PHONE_PATTERN`) | AST 동일 |
| `RRN_PATTERN` | 10–10 | `collect/cleaner.py:11–11` (`RRN_PATTERN`) | AST 동일 |
| `EMAIL_PATTERN` | 11–11 | `collect/cleaner.py:12–12` (`EMAIL_PATTERN`) | AST 동일 |
| `PII_PATTERNS` | 12–12 | `collect/cleaner.py:13–13` (`PII_PATTERNS`) | AST 동일 |
| `INLINE_NOISE` | 15–17 | `collect/cleaner.py:16–18` (`INLINE_NOISE`) | AST 동일 |
| `NOISE_LINE` | 20–31 | `collect/cleaner.py:21–32` (`NOISE_LINE`) | AST 동일 |
| `INVISIBLE` | 34–34 | `collect/cleaner.py:35–35` (`INVISIBLE`) | AST 동일 |
| `BOILERPLATE_MARKERS` | 40–40 | `collect/cleaner.py:38–38` (`BOILERPLATE_MARKERS`) | AST 동일 |
| `SENT_SPLIT` | 43–43 | `collect/cleaner.py:41–41` (`SENT_SPLIT`) | AST 동일 |
| `HEAD_PATTERNS` | 47–50 | `collect/cleaner.py:45–48` (`HEAD_PATTERNS`) | AST 동일 |
| `clean_news_body` | 52–138 | `collect/cleaner.py:51–139` (`clean_news_body`) | AST 동일 |
| `clean_news_body.note` | 60–62 | `collect/cleaner.py:60–62` (`clean_news_body.note`) | AST 동일 |
| `_apply_cleaning` | 141–144 | `collect/cleaner.py:142–145` (`apply_cleaning`) | AST 다름 |
| `is_boilerplate` | 147–148 | `collect/cleaner.py:148–150` (`is_boilerplate`) | AST 다름 |

### CELL 7 (실제 셀 7)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `REQUIRED_TEXT_FIELDS` | 5–5 | `collect/validator.py:7–7` (`REQUIRED_TEXT_FIELDS`) | AST 동일 |
| `validate_record_object` | 7–15 | `collect/validator.py:13–21` (`validate_record_object`) | AST 다름 |

### CELL 8 (실제 셀 8)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `collect_naver_related_articles` | 4–109 | `collect/naver_source.py:22–128` (`collect_naver_related_articles`) | AST 다름 |
| `collect_naver_related_articles._prefetch` | 63–67 | `collect/naver_source.py:82–86` (`collect_naver_related_articles._prefetch`) | AST 동일 |
| `list_korea_briefing_urls` | 111–127 | — | 옮기지 않음 (브리핑 코드, 범위 제외) |
| `collect_korea_briefings` | 129–143 | — | 옮기지 않음 (브리핑 코드, 범위 제외) |
| `save_articles_csv` | 145–151 | — | 옮기지 않음 (브리핑 코드가 아닌데 함께 뺌) |

### CELL 9 (실제 셀 9)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `collect_articles` | 3–18 | `collect/naver_source.py:144–159` (`NaverNewsSource.collect`) | AST 다름 |

### 번호 없음 (실제 셀 11)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `DatabaseConnectionManager` | 7–22 | `db/connection.py:7–35` (`DatabaseConnectionManager`) | AST 다름 |
| `DatabaseConnectionManager.__init__` | 9–16 | `db/connection.py:13–20` (`DatabaseConnectionManager.__init__`) | AST 동일 |
| `DatabaseConnectionManager.connect` | 19–22 | `db/connection.py:28–35` (`DatabaseConnectionManager.connect`) | AST 다름 |

### 번호 없음 (실제 셀 12)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `DATABASE` | 1–6 | `app.py` `build_services()` 안 | `DatabaseConnectionManager.from_settings(DatabaseSettings.from_env())`로 생성 |
| `DEV_DATABASE` | 9–14 | `app.py` `_optional_dev_database()` | 계정 값이 없으면 None |
| `CHUNK_CONFIG_ID` | 20–20 | `db/config_registry.py` `ConfigRegistry` 안 | 전역 → 객체 속성, `ids()`로 읽음 |
| `EMBEDDING_MODEL_ID` | 21–21 | `db/config_registry.py` `ConfigRegistry` 안 | 전역 → 객체 속성, `ids()`로 읽음 |

### CELL 10 (실제 셀 13)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `create_model` | 3–10 | `indexing/model.py:7–15` (`create_model`) | AST 다름 |

### CELL 11 (실제 셀 14)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `ChunkConfig` | 62–85 | `settings.py:48–58` (`ChunkConfig`) | AST 다름 |
| `ChunkConfig.read_model` | 81–85 | `indexing/model.py` `read_model_profile` | `ModelProfile`을 돌려줌 |
| `ArticleChunker` | 88–331 | `indexing/chunker.py:19–245` (`ArticleChunker`) | AST 다름 |
| `ArticleChunker.__init__` | 91–95 | `indexing/chunker.py:26–29` (`ArticleChunker.__init__`) | AST 동일 |
| `ArticleChunker.chunk` | 97–102 | `indexing/chunker.py:31–35` (`ArticleChunker.chunk`) | AST 동일 |
| `ArticleChunker.__token_count` | 106–108 | `indexing/chunker.py:37–39` (`ArticleChunker.__token_count`) | AST 동일 |
| `ArticleChunker.__split_sentences` | 110–114 | `indexing/chunker.py:41–44` (`ArticleChunker.__split_sentences`) | AST 동일 |
| `ArticleChunker.__split_to_fit` | 116–135 | `indexing/chunker.py:46–62` (`ArticleChunker.__split_to_fit`) | AST 동일 |
| `ArticleChunker.__tail_within_budget` | 137–151 | `indexing/chunker.py:64–77` (`ArticleChunker.__tail_within_budget`) | AST 동일 |
| `ArticleChunker.__chunk_article` | 153–331 | `indexing/chunker.py:79–245` (`ArticleChunker.__chunk_article`) | AST 동일 |
| `CHUNK_CONFIG` | 335–335 | `app.py` `build_services(chunk_config=)` | 전역 → 인자 (기본값 `ChunkConfig()`) |

### CELL 12 (실제 셀 15)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `EmbeddingConfig` | 51–67 | `settings.py:62–66` (`EmbeddingConfig`) | AST 다름 |
| `EmbeddingConfig.read_model` | 62–67 | `indexing/model.py` `read_model_profile` | `ModelProfile`을 돌려줌 |
| `ChunkEmbedder` | 70–133 | `indexing/embedder.py:13–53` (`ChunkEmbedder`) | AST 다름 |
| `ChunkEmbedder.__init__` | 74–81 | `indexing/embedder.py:20–22` (`ChunkEmbedder.__init__`) | AST 동일 |
| `ChunkEmbedder.embed` | 83–133 | `indexing/embedder.py:24–53` (`ChunkEmbedder.embed`) | AST 다름 |
| `EMBEDDING_CONFIG` | 137–137 | `app.py` `build_services(embedding_config=)` | 전역 → 인자 (기본값 `EmbeddingConfig()`) |
| `init_configs_from_model` | 140–145 | `db/config_registry.py` `ConfigRegistry.__init__` + `indexing/model.py` `read_model_profile` | 함수 → 생성자 |
| `check_config_ids` | 148–180 | `db/config_registry.py` `ConfigRegistry.check` | 함수 → 메서드 |
| `add_configs` | 183–223 | `db/config_registry.py` `ConfigRegistry.register` | 함수 → 메서드 |

### CELL 13 (실제 셀 16)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `VectorStoreManager` | 25–147 | `db/article_store.py:52–140` (`PostgresArticleStore`) | AST 다름 |
| `VectorStoreManager.save` | 28–147 | `db/article_store.py:69–88` (`PostgresArticleStore.add`) | AST 다름 |

### CELL 14 (실제 셀 17)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `VectorLoadManager` | 14–62 | `db/article_store.py` `PostgresArticleStore` | 클래스 합침 (`load`) |
| `VectorLoadManager.load` | 17–62 | `db/article_store.py:90–110` (`PostgresArticleStore.load`) | AST 다름 |

### CELL 15 (실제 셀 19)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `VectorSearchManager` | 27–183 | `search/vector.py:24–73` (`VectorSearchManager`) | AST 다름 |
| `VectorSearchManager.__init__` | 30–33 | `search/vector.py:31–33` (`VectorSearchManager.__init__`) | AST 다름 |
| `VectorSearchManager.search` | 132–183 | `search/vector.py:35–73` (`VectorSearchManager.search`) | AST 다름 |

### 번호 없음 (실제 셀 23)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `KeywordSearchManager` | 5–65 | `search/keyword.py:13–84` (`KeywordSearchManager`) | AST 다름 |
| `KeywordSearchManager.__init__` | 6–7 | `search/keyword.py:20–22` (`KeywordSearchManager.__init__`) | AST 다름 |
| `KeywordSearchManager.__terms` | 9–17 | `search/keyword.py:24–33` (`KeywordSearchManager.__terms`) | AST 동일 |
| `KeywordSearchManager.search` | 19–65 | `search/keyword.py:35–84` (`KeywordSearchManager.search`) | AST 다름 |

### 번호 없음 (실제 셀 25)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `HybridSearchManager` | 1–60 | `search/hybrid.py:11–69` (`HybridSearchManager`) | AST 다름 |
| `HybridSearchManager.__init__` | 2–4 | `search/hybrid.py:18–20` (`HybridSearchManager.__init__`) | AST 다름 |
| `HybridSearchManager.search` | 7–60 | `search/hybrid.py:22–69` (`HybridSearchManager.search`) | AST 다름 |

### CELL 16 (실제 셀 28)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `MODEL_NAME` | 17–17 | `settings.py` `GenerationConfig.model_name` | 전역 상수 → dataclass 필드 |
| `MODEL_REVISION` | 20–20 | `settings.py` `GenerationConfig.revision` | 전역 상수 → dataclass 필드 |
| `MAX_MODEL_LEN` | 21–21 | `settings.py` `GenerationConfig.max_model_len` | 전역 상수 → dataclass 필드 |
| `MAX_NEW_TOKENS` | 22–22 | `settings.py` `GenerationConfig.max_new_tokens` | 전역 상수 → dataclass 필드 |
| `INSUFFICIENT` | 25–25 | `rag/prompts.py:12–12` (`INSUFFICIENT`) | AST 동일 |
| `CITABLE_SOURCE_TYPES` | 32–32 | `settings.py` `GenerationConfig.citable_source_types` | 전역 상수 → dataclass 필드 |
| `SYSTEM_PROMPT` | 44–73 | `rag/prompts.py:15–44` (`SYSTEM_PROMPT`) | AST 동일 |
| `PLAIN_SYSTEM_PROMPT` | 77–77 | `rag/prompts.py:47–47` (`PLAIN_SYSTEM_PROMPT`) | AST 동일 |
| `CITATION_BLOCK` | 85–85 | `domain.py:69–69` (`CITATION_BLOCK`) | AST 동일 |
| `CITATION` | 88–88 | `domain.py:71–71` (`CITATION`) | AST 동일 |
| `CITATION_LIKE` | 91–91 | `rag/prompts.py:50–50` (`CITATION_LIKE`) | AST 동일 |
| `NUMBER` | 94–94 | `rag/prompts.py:52–52` (`NUMBER`) | AST 동일 |

### CELL 17 (실제 셀 29)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `normalize_url` | 14–26 | `rag/sources.py:15–26` (`normalize_url`) | AST 동일 |
| `normalize_chunks` | 29–51 | `rag/sources.py:29–47` (`normalize_chunks`) | AST 다름 |
| `group_sources` | 54–95 | `rag/sources.py:50–88` (`group_sources`) | AST 다름 |
| `build_prompt` | 98–131 | `rag/sources.py:91–118` (`build_prompt`) | AST 다름 |
| `build_prompt.block` | 103–120 | `rag/sources.py:93–108` (`build_prompt.block`) | AST 동일 |

### CELL 18 (실제 셀 30)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `numbers` | 14–20 | `rag/checks.py:10–12` (`numbers`) | AST 다름 |
| `validate_answer` | 23–60 | `rag/checks.py:15–48` (`validate_answer`) | AST 다름 |
| `public_sources` | 63–66 | `rag/checks.py:51–53` (`public_sources`) | AST 다름 |

### CELL 19 (실제 셀 31)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `gpu_memory_used_mb` | 18–36 | `rag/generator.py:18–32` (`gpu_memory_used_mb`) | AST 다름 |
| `RAGGenerator` | 38–180 | `rag/generator.py:35–173` (`RAGGenerator`) | AST 다름 |
| `RAGGenerator.__init__` | 41–47 | `rag/generator.py:42–47` (`RAGGenerator.__init__`) | AST 다름 |
| `RAGGenerator._load` | 49–65 | `rag/generator.py:49–66` (`RAGGenerator.load`) | AST 다름 |
| `RAGGenerator._generate` | 67–127 | `rag/generator.py:68–125` (`RAGGenerator.generate`) | AST 다름 |
| `RAGGenerator._generate.sample_gpu_memory` | 88–94 | `rag/generator.py:89–95` (`RAGGenerator.generate.sample_gpu_memory`) | AST 동일 |
| `RAGGenerator.create_response` | 129–166 | `rag/generator.py:127–160` (`RAGGenerator.create_response`) | AST 다름 |
| `RAGGenerator.create_plain_response` | 168–180 | `rag/generator.py:162–173` (`RAGGenerator.create_plain_response`) | AST 다름 |

### CELL 20 (실제 셀 33)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `_fileno_fallback` | 11–15 | `app.py:49–60` (`configure_runtime`) | AST 다름 |
| `generator` | 23–23 | `app.py` `build_services()` 안 | `RAGGenerator(generation_config)` 생성·적재 |

### CELL 21 (실제 셀 35)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `ProgressFn` | 16–16 | `domain.py:21–21` (`ProgressFn`) | AST 동일 |
| `_noop` | 19–21 | `domain.py:24–25` (`no_progress`) | AST 다름 |
| `CollectResult` | 26–30 | `domain.py:52–56` (`CollectResult`) | AST 다름 |
| `article_key` | 33–36 | `domain.py:46–48` (`article_key`) | AST 다름 |
| `ArticleSource` | 39–43 | `interfaces.py:14–19` (`ArticleSource`) | AST 다름 |
| `ArticleSource.collect` | 43–43 | `interfaces.py:18–19` (`ArticleSource.collect`) | AST 다름 |
| `NaverNewsSource` | 46–64 | `collect/naver_source.py:131–159` (`NaverNewsSource`) | AST 다름 |
| `NaverNewsSource.__init__` | 49–50 | `collect/naver_source.py:139–142` (`NaverNewsSource.__init__`) | AST 다름 |
| `NaverNewsSource.collect` | 52–64 | `collect/naver_source.py:144–159` (`NaverNewsSource.collect`) | AST 다름 |
| `ArticleCleaner` | 68–68 | `domain.py:43–43` (`ArticleCleaner`) | AST 다름 |
| `apply_cleaners` | 70–80 | `pipeline/evidence.py:13–23` (`apply_cleaners`) | AST 동일 |
| `VectorRepository` | 84–113 | `db/article_store.py` `PostgresArticleStore` | 클래스 합침 |
| `VectorRepository.__init__` | 92–93 | `db/article_store.py:59–61` (`PostgresArticleStore.__init__`) | AST 다름 |
| `VectorRepository.known_article_ids` | 96–109 | `db/article_store.py:63–67` (`PostgresArticleStore.known_article_ids`) | AST 다름 |
| `VectorRepository.add` | 111–113 | `db/article_store.py` `PostgresArticleStore.add` | 클래스 합침 |
| `IngestResult` | 119–123 | `domain.py:60–64` (`IngestResult`) | AST 다름 |
| `EvidencePipeline` | 126–207 | `pipeline/evidence.py:26–100` (`EvidencePipeline`) | AST 다름 |
| `EvidencePipeline.__init__` | 132–137 | `pipeline/evidence.py:36–41` (`EvidencePipeline.__init__`) | AST 다름 |
| `EvidencePipeline.ingest` | 140–173 | `pipeline/evidence.py:43–77` (`EvidencePipeline.ingest`) | AST 다름 |
| `EvidencePipeline.run` | 175–207 | `pipeline/evidence.py:79–100` (`EvidencePipeline.run`) | AST 다름 |

### CELL 23 (실제 셀 38)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `AskInput` | 3–5 | `api/routes.py:32–34` (`create_app.AskInput`) | AST 동일 |
| `ASK_CONFIG` | 8–8 | `settings.py` `AskConfig` | dict → dataclass |
| `SNIPPET_CHARS` | 9–9 | `settings.py` `AskConfig.snippet_chars` | 전역 상수 → dataclass 필드 |
| `MAX_QUESTION_CHARS` | 10–10 | `settings.py` `AskConfig.max_question_chars` | 전역 상수 → dataclass 필드 |
| `HTML` | 12–572 | `api/static/index.html` | 문자열 → 파일 (글자 같음) |
| `jobs` | 591–591 | `api/jobs.py` `JobManager` 안 | 전역 → 객체 속성 |
| `query_cache` | 594–594 | `pipeline/answer.py` `AnswerService` 안 | `globals()` 재사용 → 객체 속성 |
| `_job_queue` | 601–601 | `api/jobs.py` `JobManager` 안 | 전역 → 객체 속성 |
| `_set` | 604–606 | `api/jobs.py:65–66` (`JobManager.__set`) | AST 다름 |
| `_get_generator` | 609–614 | — | 삭제 (생성기는 생성자로 받음) |
| `_fmt_date` | 617–620 | `api/payload.py:8–11` (`_fmt_date`) | AST 동일 |
| `_build_pipeline` | 624–649 | `app.py` `build_services()` | 함수 바꿈 |
| `pipeline` | 651–651 | `app.py` `build_services()` 안 | 전역 → 지역 변수, `Services`에 담음 |
| `repository` | 652–652 | `app.py` `build_services()` 안 | `globals()` 재사용 → 매번 새로 생성 |
| `vector_search_manager` | 656–656 | `app.py` `build_services()` 안 | 전역 → 지역 변수 |
| `_collect_evidence` | 695–712 | `pipeline/answer.py:80–87` (`AnswerService.__collect_evidence`) | AST 다름 |
| `_collect_evidence.progress` | 702–704 | `api/jobs.py:72–74` (`JobManager.__run_job.progress`) | AST 다름 |
| `_answer_question` | 714–740 | `pipeline/answer.py:51–78` (`AnswerService.answer`) | AST 다름 |
| `VERDICT_META` | 745–749 | `rag/prompts.py:56–60` (`VERDICT_META`) | AST 동일 |
| `VERDICT_SYSTEM_PROMPT` | 752–779 | `rag/prompts.py:63–90` (`VERDICT_SYSTEM_PROMPT`) | AST 동일 |
| `_VERDICT_WORD` | 782–782 | `rag/prompts.py:93–93` (`VERDICT_WORD`) | AST 다름 |
| `_judge_claim` | 785–807 | `rag/verdict.py:18–40` (`ClaimJudge.judge`) | AST 다름 |
| `_run_job` | 810–831 | `api/jobs.py:68–79` (`JobManager.__run_job`) | AST 다름 |
| `_worker` | 834–847 | `api/jobs.py:46–59` (`JobManager.run_worker`) | AST 다름 |
| `_answer_lines` | 851–865 | `api/payload.py:14–28` (`answer_lines`) | AST 다름 |
| `_to_ui_payload` | 868–925 | `api/payload.py:31–89` (`to_ui_payload`) | AST 다름 |
| `_to_ui_payload.snippet` | 873–876 | `api/payload.py:37–40` (`to_ui_payload.snippet`) | AST 다름 |
| `app` | 929–929 | `api/routes.py` `create_app()` | 전역 → 함수 안에서 생성 |
| `index` | 932–934 | `api/routes.py:39–41` (`create_app.index`) | AST 다름 |
| `all_errors` | 938–941 | `api/routes.py:44–47` (`create_app.all_errors`) | AST 동일 |
| `ask` | 945–960 | `api/routes.py:50–57` (`create_app.ask`) | AST 다름 |
| `ask_status` | 964–969 | `api/routes.py:60–65` (`create_app.ask_status`) | AST 다름 |
| `_prev` | 980–980 | `app.py` `serve()` 안 | `globals()` → 모듈 전역 `_current_server` |
| `server` | 986–986 | `app.py` `serve()` 안 | 포트 인자로 받음 |
| `tunnel` | 1000–1000 | `app.py` `serve()` 안 | 토큰 인자로 받음 |

## 3-1. 노트북에 없던 새 정의

| 파일 | 정의 | 줄 |
|---|---|---|
| `api/__init__.py` | `__all__` | 9–9 |
| `api/jobs.py` | `JobManager` | 18–79 |
| `api/jobs.py` | `JobManager.__init__` | 25–29 |
| `api/jobs.py` | `JobManager.status` | 42–44 |
| `api/jobs.py` | `JobManager.stop` | 61–63 |
| `api/jobs.py` | `JobManager.submit` | 31–40 |
| `api/jobs.py` | `_DROP_JOBS` | 15–15 |
| `api/jobs.py` | `_MAX_JOBS` | 14–14 |
| `api/routes.py` | `create_app` | 17–67 |
| `api/routes.py` | `load_index_html` | 12–14 |
| `app.py` | `Services` | 35–46 |
| `app.py` | `_current_server` | 31–31 |
| `app.py` | `_optional_dev_database` | 63–68 |
| `app.py` | `build_services` | 71–127 |
| `app.py` | `serve` | 130–166 |
| `collect/__init__.py` | `__all__` | 7–7 |
| `collect/extractor.py` | `parse_naver_article` | 71–120 |
| `db/__init__.py` | `__all__` | 11–12 |
| `db/_time.py` | `KST` | 16–16 |
| `db/_time.py` | `_load_kst` | 7–13 |
| `db/_time.py` | `format_published_at` | 27–29 |
| `db/_time.py` | `parse_published_at` | 19–24 |
| `db/article_store.py` | `PostgresArticleStore.__save_article` | 113–140 |
| `db/article_store.py` | `_INSERT_ARTICLE` | 17–21 |
| `db/article_store.py` | `_INSERT_CHUNK` | 29–33 |
| `db/article_store.py` | `_INSERT_EMBEDDINGS` | 38–42 |
| `db/article_store.py` | `_KNOWN_ARTICLES` | 9–16 |
| `db/article_store.py` | `_LOAD_CHUNKS` | 43–49 |
| `db/article_store.py` | `_SAVED_STATUS` | 23–28 |
| `db/article_store.py` | `_SELECT_ARTICLE` | 22–22 |
| `db/article_store.py` | `_SELECT_CHUNK` | 34–37 |
| `db/config_registry.py` | `ConfigRegistry` | 29–108 |
| `db/config_registry.py` | `ConfigRegistry.__chunk_parameters` | 95–102 |
| `db/config_registry.py` | `ConfigRegistry.__embedding_arguments` | 104–108 |
| `db/config_registry.py` | `ConfigRegistry.__init__` | 37–46 |
| `db/config_registry.py` | `ConfigRegistry.check` | 53–70 |
| `db/config_registry.py` | `ConfigRegistry.ids` | 48–51 |
| `db/config_registry.py` | `ConfigRegistry.register` | 72–93 |
| `db/config_registry.py` | `_INSERT_CHUNK` | 15–18 |
| `db/config_registry.py` | `_INSERT_MODEL` | 23–26 |
| `db/config_registry.py` | `_SELECT_CHUNK` | 11–14 |
| `db/config_registry.py` | `_SELECT_MODEL` | 19–22 |
| `db/connection.py` | `DatabaseConnectionManager.from_settings` | 23–25 |
| `db/question_log.py` | `QuestionLog` | 7–24 |
| `db/question_log.py` | `QuestionLog.__init__` | 13–14 |
| `db/question_log.py` | `QuestionLog.record` | 16–24 |
| `db/question_log.py` | `_INSERT_QUESTION` | 4–4 |
| `domain.py` | `Chunk` | 17–17 |
| `domain.py` | `SearchHit` | 18–18 |
| `indexing/__init__.py` | `__all__` | 6–6 |
| `indexing/model.py` | `model_name` | 18–20 |
| `indexing/model.py` | `read_model_profile` | 23–32 |
| `interfaces.py` | `AnswerGenerator` | 57–66 |
| `interfaces.py` | `AnswerGenerator.create_plain_response` | 65–66 |
| `interfaces.py` | `AnswerGenerator.create_response` | 61–62 |
| `interfaces.py` | `ArticleStore` | 22–35 |
| `interfaces.py` | `ArticleStore.add` | 30–31 |
| `interfaces.py` | `ArticleStore.known_article_ids` | 26–27 |
| `interfaces.py` | `ArticleStore.load` | 34–35 |
| `interfaces.py` | `Searcher` | 38–46 |
| `interfaces.py` | `Searcher.search` | 45–46 |
| `interfaces.py` | `TextGenerator` | 49–54 |
| `interfaces.py` | `TextGenerator.generate` | 53–54 |
| `pipeline/__init__.py` | `__all__` | 8–8 |
| `pipeline/answer.py` | `AnswerResult` | 17–24 |
| `pipeline/answer.py` | `AnswerService` | 27–87 |
| `pipeline/answer.py` | `AnswerService.__init__` | 37–44 |
| `pipeline/answer.py` | `AnswerService.question_id` | 47–49 |
| `rag/__init__.py` | `__all__` | 5–5 |
| `rag/verdict.py` | `ClaimJudge` | 9–40 |
| `rag/verdict.py` | `ClaimJudge.__init__` | 15–16 |
| `search/__init__.py` | `__all__` | 9–9 |
| `search/vector.py` | `_SEARCH_SQL` | 14–21 |
| `settings.py` | `AskConfig` | 97–102 |
| `settings.py` | `DatabaseSettings` | 16–31 |
| `settings.py` | `DatabaseSettings.from_env` | 24–31 |
| `settings.py` | `GenerationConfig` | 84–93 |
| `settings.py` | `ModelProfile` | 70–80 |
| `settings.py` | `RelatedNewsConfig` | 35–44 |

## 4. 코드 단위 실제 추가·변경 사항

`docs/노트북_대비_차이.md` 1~6장을 그대로 옮기고, 이후 바뀐 설치 방식(4.7)을 더했다. 표시: **[허락]** 사용자가 정한 범위 안의 변경, **[임의]** 사용자에게 묻지 않고 판단한 변경, **[불필요]** 하지 않아도 됐던 변경.

### 4.1 동작이 달라질 수 있는 변경 (가장 중요)

| # | 위치 | 노트북 | 모듈 | 구분 |
|---|---|---|---|---|
| 1-1 | `collect/naver_api.py` `api_headers` | `try/except`로 감싸고 `RuntimeError("Drive의 .env에 NAVER API HUB의 ...")`, 값 없으면 `ValueError("네이버 API 인증정보가 비어 있습니다.")` | `try/except` 삭제. `ValueError` 문구를 "…비어 있습니다. .env에 NAVER_CLIENT_ID와 NAVER_CLIENT_SECRET을 넣으세요."로 바꿈 | 임의 |
| 1-2 | `app.py` `_optional_dev_database` | `DEV_DATABASE`를 항상 만듦 (값이 없어도 None으로 생성) | `.env`에 `DB_USER`/`DB_PASSWORD`가 없으면 None. 이때 `register()`는 새 오류("설정 등록에는 개발자 계정 연결(dev_database)이 필요합니다.") | 임의 |
| 1-3 | `settings.py` `DatabaseSettings.from_env` | `os.getenv` 값을 그대로 넘김 (없으면 None으로 접속 시도) | 값이 없으면 시작 단계에서 `ValueError(".env에 DB 접속 정보가 없습니다: …")` | 임의 |
| 1-4 | `pipeline/answer.py` `__query_cache` | `query_cache = globals().get("query_cache") or {}` — 서버 셀을 다시 실행해도 캐시 유지 | `AnswerService` 객체 안에 둠. `build_services()`를 다시 실행하면 캐시가 사라짐 (`serve()`만 다시 실행하면 유지) | 임의 |
| 1-5 | `app.py` 저장소 | `globals().get("repository") or VectorRepository()` — 기존 객체 재사용 | 항상 새로 만듦 (DB 저장이라 실제 영향은 없을 것으로 보이나 확인 안 함) | 임의 |
| 1-6 | `app.py` / `rag/verdict.py` / `collect/naver_source.py` 생성기 | `_get_generator()`: 전역 `generator`가 없으면 새로 만듦. `NaverNewsSource`도 generator가 없으면 전역에서 찾음 | 이 대체 경로를 없앰. 생성기는 반드시 생성자로 받음 | 임의 |
| 1-7 | `api/jobs.py` + `pipeline/answer.py` 진행률 | `_set(status="running", percent=2, stage="처리 시작")` 한 번 | `status="running"`을 먼저 넣고, `answer()`가 따로 `(2, "처리 시작")`을 보냄. 그 짧은 사이 상태는 `running / 0% / 대기 중` | 임의 |
| 1-8 | `pipeline/answer.py` 소요 시간 | `_run_job` 맨 앞에서 측정 시작 | `answer()` 맨 앞에서 측정 시작 (끝나는 지점은 같음, 차이는 함수 호출 한 번 정도) | 임의 |
| 1-9 | `db/question_log.py` `record` | 반환값 없음 | 성공 `True` / 실패 `False`를 돌려줌 (반환값 추가). `question_log`를 안 넘기면 질문 저장을 건너뜀 | 임의 |
| 1-10 | `db/config_registry.py` 문구 | `"…개발자 계정으로 add_configs()를 실행해 등록하세요."`, `"설정 ID가 없습니다. check_config_ids()를 먼저 실행해야 합니다."`, `print("설정 등록 완료: CHUNK_CONFIG_ID=…, EMBEDDING_MODEL_ID=…")` | `ConfigRegistry.register()`, `ConfigRegistry.check()`, `config_id=…, model_id=…`로 바꿈 | 임의 |
| 1-11 | `db/article_store.py` 오류 문구 | `f"기존 정제 본문과 일치하지 않습니다: {url}"` (`url` = 청크의 URL) | `{art.url}` (`article_map`이 `art.url`로 만들어져 같은 값) | 임의 |
| 1-12 | `db/_time.py` 시간대 | `ZoneInfo("Asia/Seoul")` | `ZoneInfo`를 못 쓰면 고정 +9시간으로 대체 (Windows 시험용) | 임의 |
| 1-13 | `app.py` `serve` | 포트 8000 고정, 토큰은 `os.getenv("NGROK_TOKEN")`, 이전 서버는 `globals().get("server")` | `port`, `ngrok_token` 인자 추가, 이전 서버는 모듈 전역 `_current_server` | 임의 |
| 1-14 | `api/jobs.py` `stop()` | 없음 | 큐에 None을 넣는 `stop()` 추가 (노트북 `_worker`의 None 종료 처리는 원래 있음) | 임의 |
| 1-15 | import 시점 | 셀 맨 위에서 import | `psycopg`·`pgvector`(connect 안), `bs4`(parse_naver_article 안), `sentence_transformers`(create_model 안), `bm25s`(search 안), `fastapi`(create_app 안), `uvicorn`·`pyngrok`(serve 안)으로 옮김 | 임의 |
| 1-16 | `settings.py` 설정 | `ChunkConfig`·`EmbeddingConfig`는 일반 `@dataclass`. 객체를 만든 뒤 값을 바꿀 수 있음 | `frozen=True`. 바꾸려면 새 객체를 만들어야 함 | 임의 |

### 4.2 구조·인터페이스 변경 (이름·인자·반환값·공개 범위)

사용자 허락: "함수 입력·반환값은 최대한 유지하되, 불가피하거나 더 나은 경우는 바꿔도 된다", 은닉화 필수. 다만 하나하나 묻지는 않았다.

#### 2-1. 이름 변경
| 노트북 | 모듈 |
|---|---|
| `_apply_cleaning` | `apply_cleaning` |
| `_RelatedNewsAPIError` | `RelatedNewsAPIError` |
| `_related_normalize_text` / `_related_search_text` / `_related_naver_url` / `_related_api_headers` / `_related_search_api` | `normalize_text` / `search_text` / `naver_url` / `api_headers` / `search_api` |
| `KOREA_MIN_BODY_CHARS` (200) | `MIN_BODY_CHARS_NON_NEWS` (200) |
| `VectorStoreManager.save` | `PostgresArticleStore.add` |
| `VectorLoadManager.load` | `PostgresArticleStore.load` |
| `VectorRepository` | `PostgresArticleStore`로 합침 |
| `check_config_ids` / `add_configs` / `init_configs_from_model` | `ConfigRegistry.check` / `.register` / 생성자 + `read_model_profile` |
| `ChunkConfig.read_model` / `EmbeddingConfig.read_model` | `indexing.read_model_profile` → `ModelProfile` |
| `RAGGenerator._load` / `._generate` | `.load` / `.generate` (공개로 바꿈) |
| `_noop` | `no_progress` |
| `_VERDICT_WORD` | `VERDICT_WORD` (rag/prompts.py로 이동) |
| `_answer_lines` / `_to_ui_payload` | `answer_lines` / `to_ui_payload` |
| `_answer_question` / `_collect_evidence` | `AnswerService.answer` / `.__collect_evidence` |
| `_judge_claim` | `ClaimJudge.judge` |
| `_set` / `_run_job` / `_worker` | `JobManager.__set` / `.__run_job` / `.run_worker` |
| `collect_articles` | `NaverNewsSource.collect` 안으로 합침 |
| `_fileno_fallback` | `configure_runtime` 안으로 합침 (`sys.stdout.fileno = lambda: 1` 직접 대입) |

#### 2-2. 인자·반환값 변경
| 대상 | 노트북 | 모듈 |
|---|---|---|
| `RAGGenerator.__init__` | `(model_name=MODEL_NAME, revision=MODEL_REVISION, backend=None)` | `(config=None, backend=None)` |
| `NaverNewsSource.__init__` | `(generator=None)` | `(generator, config=None, question_log=None)` |
| `PostgresArticleStore.__init__` | `VectorRepository()` 인자 없음 | `(database, config_registry)` |
| `VectorSearchManager.__init__` | `(model)` | `(model, database)` |
| `KeywordSearchManager.__init__` / `.search` | `(analyzer)` / `search(query, chunks, article_ids=None, top_k=4)` | `(analyzer, store)` / `search(query, article_ids=None, top_k=4)` — 청크를 받지 않고 저장소에서 직접 읽음 |
| `HybridSearchManager.search` | 키워드 검색에 `VectorLoadManager().load(article_ids)["chunks"]`를 넘김 | `keyword.search(query, article_ids, candidate_k)` |
| `_judge_claim` → `judge` | `(text, rag, payload)` — `payload["insufficient"]` 사용 | `(text, rag, insufficient)` — 값은 `bool(rag.get("insufficient_evidence"))`로 같음 |
| `_to_ui_payload` → `to_ui_payload` | 전역 `SNIPPET_CHARS`, `ASK_CONFIG` 사용 | `config=None` 인자 추가 (`AskConfig`) |
| `_answer_question` → `answer` | `(job_id, text, compare)` → `(rag, retrieved, plain, info)` | `(text, compare=False, on_progress)` → `AnswerResult(rag, retrieved, plain, info, elapsed_ms, verdict)`. 판정·소요 시간을 이 안으로 옮김 |
| `_run_job` | 시간 측정·판정·변환 모두 처리 | `service.answer()` 결과로 변환만 함 |
| `build_search_plan`, `search_api`, `collect_naver_related_articles` | `config["max_queries"]` 같은 dict 접근 | `config.max_queries` 같은 속성 접근 (`RelatedNewsConfig` dataclass) |
| `group_sources` 기본값 | `CITABLE_SOURCE_TYPES` | `GenerationConfig.citable_source_types` |
| `create_response` | `group_sources(chunks)` (기본값 사용) | `group_sources(chunks, self.__config.citable_source_types)` |
| `ingest`, `run` 타입 표기 | `on_progress: ProgressFn = _noop` | `on_progress=no_progress` (타입 표기 삭제) |
| `apply_cleaning`, `validate_record_object` 타입 표기 | `art: Article` | `art` (타입 표기 삭제) |
| `ArticleCleaner` | `Callable[[object], Optional[object]]` | `Callable[[Article], Optional[Article]]` |
| `article_key` | 반환 표기 없음 | `-> str` 추가 |
| `ArticleSource.collect` | `collect(self, text, known_article_ids) -> CollectResult: ...` | 타입 표기·docstring 추가 |
| `DatabaseConnectionManager.__init__` | `"sslmode": "require"` | `"sslmode": "require",` (쉼표 추가) — 불필요 |

#### 2-3. 공개 → 비공개(은닉화)
- `RAGGenerator`: `model_name, revision, backend, llm, tokenizer, gpu_name` → `__config, __backend, __llm, __tokenizer, __gpu_name`
- `NaverNewsSource.generator` → `__generator`
- `EvidencePipeline.source / cleaners / chunker / embedder / repository` → `__…` (노트북 cell 23은 `pipeline.repository`를 밖에서 썼음)
- `HybridSearchManager._vector / _keyword` → `__vector / __keyword`
- `ChunkConfig`의 ClassVar `TOKENIZER_NAME, SEMANTIC_MODEL, SEMANTIC_MODEL_DTYPE`, `EmbeddingConfig`의 ClassVar `MODEL_NAME, WEIGHT_DTYPE, MAX_TOKENS, DIMENSION` 삭제 → `ModelProfile`
- `ChunkEmbedder` 결과의 `"embedding_model"`: `EmbeddingConfig.MODEL_NAME` → `model_name(self.__model)` (같은 값)

#### 2-4. 쪼개거나 옮긴 것
- `extract_from_url` → HTML 받기(`extract_from_url`) + 파싱(`parse_naver_article`)으로 나눔. 파싱 내용은 같음.
- `VectorStoreManager.save` 반복문 안쪽 → `__save_article`(staticmethod)으로 분리. `continue` → `return`.
- SQL 문자열을 메서드 밖 상수로 뺌 (`_KNOWN_ARTICLES`, `_INSERT_ARTICLE`, `_SELECT_ARTICLE`, `_SAVED_STATUS`, `_INSERT_CHUNK`, `_SELECT_CHUNK`, `_INSERT_EMBEDDINGS`, `_LOAD_CHUNKS`, `_SEARCH_SQL`, config 4개, `_INSERT_QUESTION`). SQL 글자는 같음(2·5단계에서 확인).
- 발행 시각 변환을 `parse_published_at` / `format_published_at`으로 뺌.
- `collect_articles` 안의 질문 저장 → `QuestionLog`.
- `[근거 N]` 정규식 `CITATION`, `CITATION_BLOCK` → `domain.py`.
- `ask()` 안의 작업 등록·정리(100개 넘으면 50개 삭제) → `JobManager.submit` (상수 `_MAX_JOBS=100`, `_DROP_JOBS=50` 추가).
- HTML 문자열 → `api/static/index.html` 파일 (글자 같음 확인).

### 4.3 불필요한 수정 (동작은 같음)

#### 3-1. 한 줄 `if`를 두 줄로 바꿈
- `collect/cleaner.py` `clean_news_body`: `if not hit and is_boilerplate(p): hit = "광고·구독 문구"` (+ 빈 줄 하나 추가)
- `collect/extractor.py` `_naver_press` 2곳, `_fetch_html` 2곳, `_meta` 1곳
- `pipeline/evidence.py` `ingest`: `if article_key(art) in seen: continue`

#### 3-2. 들여쓰기·줄바꿈만 바꿈
- `collect/naver_source.py`: `"search_log": [], "collection_log": []}` 줄, `if normalize_text(term) in searchable]` 줄의 들여쓰기, `headers = …` / `known_urls = …` 뒤 주석 위치 맞춤
- `indexing/chunker.py` `__split_to_fit`: `decode(` 3줄 → 1줄
- `search/hybrid.py` `search`: 시그니처 줄 끝 공백 삭제, 들여쓰기 변경, 빈 줄 삭제
- `indexing/model.py` `create_model`: 주석 정렬 공백
- `collect/extractor.py` `parse_naver_article`: `related.decompose() #` → `related.decompose()  #`
- `rag/generator.py` `load`: `LLM(` 인자 들여쓰기 2칸 → 4칸, `generate` 안 빈 줄 2곳 추가

#### 3-3. 주석 문구를 바꿈 (예시, 전체는 `docs/노트북_대비_차이_부록1_함수별차이.txt`)
- "발행일 언론사 값이 비어 있으면(False) 경고 추가." → "발행일·언론사 값이 비어 있으면 경고 추가"
- "~합니다." 체 → "~한다." 체 (chunker, embedder, article_store, vector 등 다수)
- "[CLS] 같은 특수 토큰을 빼고…" → "특수 토큰을 빼고…"
- "(+1: i번과 i+1번 사이 → …)" → "(i번과 i+1번 사이 → …)"
- "CITABLE_SOURCE_TYPES 에 input 을 넣었을 때만 해당" → "citable_source_types에 input을 넣었을 때만 해당"
- "★ 변경 / ★ 추가" 표시 삭제 (rag/generator.py, rag/sources.py)
- "[테스트 경로]" → "[시험 경로]"
- "CELL 15의 정규식 재사용" 삭제 (`answer_lines` docstring)
- `index()` docstring "앞 셀에서 정의한 HTML 문자열을 그대로 반환." → "메인 화면."
- docstring 문구 변경: `article_key`, `CollectResult`, `IngestResult`, `ArticleSource`, `EvidencePipeline`, `numbers`, `validate_answer`, `public_sources`, `gpu_memory_used_mb`, `create_plain_response`, `normalize_chunks`, `build_prompt`, `VectorSearchManager.search`, `RAGGenerator`, `run_worker`, `__run_job`, `validate_record_object`, `_llm_build_queries`, `build_search_plan`, `_to_ui_payload`
- `RelatedNewsConfig` 필드 주석을 줄임 (예: "(포함 관계 표현을 제거한 뒤 적용)", "(연결 실패·시간 초과·429·5xx일 때 재시도, 첫 시도 포함)" 삭제)
- `GenerationConfig`, `AskConfig` 주석을 새로 씀 (노트북 CELL 16 주석과 다름, "CELL 16와 같은 값" 삭제)

#### 3-4. 노트북 주석을 지움 (880줄, 전체는 `docs/노트북_대비_차이_부록2_빠진주석.txt`)
- **설명 주석 삭제 [임의·불필요]**: 함수 안 설명 주석 다수. 예:
  - `validate_answer`: "발견한 문제들을 문자열로 모으는 목록", "인용을 못 찾았으니 이 줄의 나머지 검사는 건너뜀", "sources[number - 1]: …" 등 9줄
  - `numbers`: 처리 단계 1)~4) 설명 4줄
  - `RAGGenerator.generate`: "입력 토큰 수", "생성 직전 GPU 메모리", "측정 스레드" 등 15줄 안팎
  - `normalize_url`, `normalize_chunks`, `group_sources`, `build_prompt`: 설명 주석 다수
  - `ArticleChunker`: "의존성 주입: …", "추상화: …", "은닉화: …", 각 단계 머리 주석 6줄
  - `ChunkEmbedder`: "추상화: …", "모델 출력 → float32 변환 → L2 정규화", `encode` 인자 설명 3줄 등
  - `EvidencePipeline`: `self.source = source  # ArticleSource` 등 속성 설명, "의미 기반 청킹", "청크를 벡터로 변환", "원인 예외를 연결해서 다시 던짐" 등
  - `_llm_build_queries`: "# 에러 원인 출력", 인자 설명 주석
  - `_related_*` 함수들: 인자 설명 주석 (`# value : 검색 키워드 ,기사제목 요약` 등)
- **셀 머리 설명 블록 삭제 [임의]**: 각 셀 맨 위 "CELL N. …", "이 셀의 구성", 클래스·메서드 설명 목록(cell 11의 ➔ 목록 50줄 안팎, cell 16 시스템 프롬프트 규칙 설명, 정규식 설명 등)
- **"변경:", "(기존)" 표시 주석과 주석 처리된 옛 코드 삭제 [허락]**: 사용자 결정 "주석으로 남긴 옛 코드는 새 모듈로 옮기지 않는다"
- **import 줄 옆 주석 삭제**: 노트북 CELL 2의 import 설명 주석

#### 3-5. docstring·주석 새로 추가 [임의]
- 노트북에 없던 docstring: `is_boilerplate`, `_naver_press`, `_fetch_html`, `_meta`, `RelatedNewsAPIError`, `normalize_text`, `search_text`, `naver_url`, `api_headers`, `search_api`, `Article`, `DatabaseConnectionManager`, `ArticleChunker`·`ChunkEmbedder`·`VectorSearchManager`·`KeywordSearchManager`·`HybridSearchManager`·`PostgresArticleStore`·`NaverNewsSource` 클래스 설명, `ingest`, `load`, `generate`, 모든 모듈 파일 머리 docstring
- 새 주석: `KeywordSearchManager.__terms` "명사(N)·동사/형용사(V)·부사(M) 계열과 …", `VectorSearchManager.search` "top_k는 1 이상의 정수. bool은 …" (노트북의 주석 처리된 옛 search에서 가져옴), `connect()` "psycopg·pgvector는 실제로 접속할 때만 …", `collect_naver_related_articles` docstring에 "config: RelatedNewsConfig" 줄, generator 설명 "RAGGenerator 인스턴스" → "TextGenerator"

### 4.4 노트북에 없던 새 코드 [임의, 구조 작업으로 추가]
- `settings.py`: `DatabaseSettings`, `RelatedNewsConfig`, `ModelProfile`, `GenerationConfig`, `AskConfig`
- `interfaces.py`: `ArticleStore`, `Searcher`, `TextGenerator`, `AnswerGenerator` (노트북에는 `ArticleSource`만 있음)
- `domain.py`: `Chunk`, `SearchHit` 타입 별칭
- `db/`: `ConfigRegistry`, `QuestionLog`, `DatabaseConnectionManager.from_settings`, `_time.py`
- `indexing/model.py`: `model_name`, `read_model_profile`
- `pipeline/answer.py`: `AnswerService`, `AnswerResult`, `question_id`
- `rag/verdict.py`: `ClaimJudge`
- `api/`: `JobManager`, `create_app`, `load_index_html`
- `app.py`: `Services`, `build_services`, `serve`, `configure_runtime`, `_optional_dev_database`, `_current_server`
- 각 패키지 `__init__.py`의 `__all__`
- `tests/` 전체, `docs/` 3개, `run.ipynb`, `pyproject.toml`, `README.md`, `VeriFive_모듈화_전체_변경내역.md`

### 4.5 노트북에서 옮기지 않은 것
- 브리핑: `KOREA_*` 상수, `_KOREA_DATE`, `_KOREA_HEADER_NOISE`, `extract_from_korea_briefing`, `list_korea_briefing_urls`, `collect_korea_briefings` [허락]
- `save_articles_csv` (CELL 8) — 브리핑 코드가 아닌데 같이 뺐다. 따로 묻지 않음 [임의]
- GitHub 연동 셀(cell 22) [허락]
- 주석 처리된 옛 코드 전부 [허락]
- `ENV_PATH`, `drive.mount`, `load_dotenv` → `run.ipynb` 2번 셀로 옮김
- 노트북 CELL 2의 import 목록 중 모듈에서 안 쓰는 것(`csv`, `hashlib`, `deepcopy`, `Path`, `FileResponse` 등)

### 4.6 run.ipynb 차이
- 1번 셀: 머리 주석 "CELL 1." → "1. 설치." [불필요]. 주석 처리된 옛 `%pip` 줄 삭제 [허락]. `%pip install -q bm25s kiwipiepy`와 그 설명 주석 추가 [허락 범위 안이지만 위치는 임의]
- 1번 셀: `%pip install "verifive @ git+https://github.com/Team-VeriFive/News-and-Document-Summarization-Fact-Checking-System.git@main#subdirectory=2_advancedProject/notebooks/verifive_module_v1"`와 그 주석 `# 모듈화 파일 라이브러리로 설치` 추가 — `pyproject.toml`로 GitHub main 브랜치의 모듈을 설치 (moduleTest와 같은 방식)
- 2번 셀: 노트북 CELL 2 import 대부분 삭제. 처음에는 `MODULE_DIR` + `sys.path`로 Drive 폴더의 모듈을 찾게 했으나(moduleTest의 설치 방식을 확인하지 않고 제가 만든 방식 [임의, 잘못]) 지금은 그 줄과 머리 주석의 "모듈 경로 등록"을 지움. `import sys`는 쓰이지 않지만 남아 있음 (4.7 참고)
- 3·4번 셀, 설정 등록 셀: 새로 만듦
- 마크다운 "## **중복 토큰에러시 실행해주세요**" → "## 중복 토큰 에러 시 실행" (굵게 표시 삭제, 띄어쓰기·문구 변경) [불필요]. 둘째 줄 "# 1. 2. 3 순으로 실행해주세요"는 같음
- CELL 23-1~3 코드는 같음

### 4.7 설치 방식 변경 (pyproject.toml)

- `pyproject.toml` 신규: `moduleTest/pyproject.toml`과 같은 내용에 `[tool.setuptools.package-data] "verifive.api" = ["static/index.html"]`를 더함 (UI 화면 파일이 설치에 포함되도록).
- `run.ipynb` 셀 2: 첫 `%pip install` 줄 다음에 `# 모듈화 파일 라이브러리로 설치`와 `%pip install "verifive @ git+https://github.com/Team-VeriFive/News-and-Document-Summarization-Fact-Checking-System.git@main#subdirectory=2_advancedProject/notebooks/verifive_module_v1"` 추가.
- `run.ipynb` 셀 3: `MODULE_DIR`·`sys.path` 4줄과 앞 빈 줄 삭제, 머리 주석에서 "모듈 경로 등록" 삭제. (`import sys`는 쓰이지 않지만 남아 있음)

## 5. 실행 구조 변화 및 유의사항

- 원본은 셀을 위에서부터 실행하며 전역 변수로 객체를 공유했다. 모듈은 `app.build_services()`가 DB 연결·임베딩 모델·생성기·설정 ID 확인·저장소·파이프라인·검색기·작업 관리자·FastAPI 앱을 한 번에 만들어 `Services`로 돌려주고, `app.serve(services)`가 서버를 실행한다.
- `build_services()`를 다시 실행하면 질문 캐시(`query_cache`)와 작업 목록이 새로 만들어진다. 원본은 `globals()`로 이전 값을 재사용했다.
- `.env`를 읽은 뒤에 `verifive`를 import해야 한다 (DB 접속 정보를 `build_services()`에서 읽음).
- 설치는 GitHub main 브랜치에서 한다. `verifive_module_v1` 폴더가 main에 올라가 있어야 설치된다.
- 키워드·하이브리드 검색(`search/keyword.py`, `search/hybrid.py`)은 옮겼지만 서비스에는 연결하지 않았다 (원본과 같음).
- 원본 버그(`naver_url`이 read.naver URL에서 AttributeError)는 고치지 않고 그대로 옮겼다.

## 6. 수정하지 않은 핵심 기능

- 로직 줄이 원본과 같고 차이가 주석·이름·설정 접근뿐인 것: `ArticleChunker` 전체(AST 동일), `ChunkEmbedder.embed`, `VectorSearchManager.search`, `HybridSearchManager.search`의 점수 결합, `group_sources`, `build_prompt`, `validate_answer`, `create_response`, `collect_naver_related_articles`, `parse_naver_article`, SQL 전부, `index.html`.
- 시스템 프롬프트(`SYSTEM_PROMPT`, `PLAIN_SYSTEM_PROMPT`, `VERDICT_SYSTEM_PROMPT`, `_QUERY_GEN_SYSTEM_PROMPT`), 정제 규칙 정규식, 인용 정규식은 글자까지 같다.
- 검색 고도화, SQL 변경, DB 스키마 변경, 프롬프트 변경, 모델 교체는 하지 않았다.

## 7. 검증 방법 및 결과

- 정의 대응: 원본 코드 셀과 모듈 파일을 AST로 파싱해 함수·클래스·메서드·중첩 함수·셀 최상위 대입문 단위로 짝을 짓고 `ast.dump`로 비교했다. 이름이 바뀐 것은 `docs/노트북_대비_차이_부록1_함수별차이.txt`의 대응과 직접 확인한 대응으로 짝지었다. 결과는 1절·3절.
- 단위 시험: `python -m unittest discover -s tests -t .` → 94개 실행, 통과 (로컬에 bs4·fastapi가 없어 2개 건너뜀). 가짜 DB·가짜 모델을 쓰며 실제 DB에 접속하지 않는다.
- 문법 검사: `verifive/**/*.py` 38개 `py_compile` 통과.
- 실제 Colab GPU, Neon, 네이버 API, ngrok 연결 및 실제 모델 추론은 이 폴더 코드로 실행하지 않았다.

## 부록

- 함수별 줄 단위 차이: `docs/노트북_대비_차이_부록1_함수별차이.txt` (`cellNN`은 0부터 센 셀 순번)
- 모듈로 옮기지 않은 원본 주석 880줄: `docs/노트북_대비_차이_부록2_빠진주석.txt`
