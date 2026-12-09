# VeriFive — 원본 대비 Python 모듈화 전체 변경 내역

## 0. 비교 기준과 범위

- 원본: `DB_연결_테스트 (1).ipynb` (37개 셀). SHA-256: `2d2bb4940c7a3baf504d4db7edc1895bbe88075d6d148b3fd151fcf1a388a156`.
- 결과: `VeriFive_modular.zip` 내부 `VeriFive_modular/run.ipynb` 및 `verifive/*.py` 21개. SHA-256: `272bcee3538cff9545235d4e5874f954d86fa667c661e88a7669bf8cc309a1e1`.
- 비교 방향: 원본 → 모듈화 ZIP. 이후 별도로 첨부된 Drive 기반 서비스/평가 노트북은 모듈화 원본이 아니므로 본 비교에 섞지 않았습니다. T4용 7B 모델 및 Drive 경로 설정은 후속 제안일 뿐, 이 ZIP에 실제 반영되지 않았습니다. 로컬 수정본이나 GitHub에 이후 커밋한 내용은 이 자료의 비교 대상이 아닙니다.
- 셀 번호는 파일 내 실제 순번(마크다운 포함, 1부터)과 기존 주석의 CELL 번호를 구분합니다. 줄 번호는 각 셀 또는 각 .py 파일 첫 줄부터 1로 셉니다. 빈 줄 및 파일 끝 개행의 정리와 함수 래핑에 따른 들여쓰기 변경은 로직 수정과 구분합니다.
- 이번 작업은 비교 문서 작성입니다. 원본 및 ZIP은 변경하지 않았습니다. GPU·Neon·네이버 API·ngrok 실연동을 새로 실행하지 않았습니다.

## 1. 전체 결과 요약

- 원본 셀 37개 → 실행 노트북 16개 셀 + Python 파일 21개 + README.md.
- 원본에서 모듈로 옮겨진 비공백 소스 행: 2,744개. 이동 대상 중 대응되지 않은 비공백 행: 0개.
- 모듈로 이동한 원본 함수·클래스·메서드·중첩 함수 정의 103개: AST 전부 일치. 모듈의 Python 주석 토큰 921개: 원본과 동일(중복 포함). HTML 문자열 값도 동일.
- 이동된 비공백 소스 행 중 예상한 들여쓰기 외 문자 차이: 0개.
- 기존 소스의 내부 기능 변경: 발견되지 않음. 단, 실행 시점과 전역 네임스페이스 범위는 달라졌습니다. 추가 함수는 `load_generator()`, `initialize()`, `run()`이며 import·실행 호출·전역 선언이 추가됐습니다.
- 원본 설치 셀 및 토큰 복구 셀 유지. 검색 고도화, SQL 변경, DB 스키마 변경, 프롬프트 변경, 모델 교체, 평가 기능 추가 없음.

## 2. 셀 단위 전체 대응표

| 원본 실제 순번 | 원본 CELL | 원본 줄 수 | 결과 위치(실제 줄 범위) | 변화 |
|---:|---|---:|---|---|
| 1 | CELL 1 | 9 | `run.ipynb` 셀 2 | 원문 동일 |
| 2 | CELL 2 | 56 | 1–45 → `common.py:1–44`<br>46–56 → `models.py:4–14` | 공통 import·환경 설정과 Article 데이터 모델 분리. |
| 3 | CELL 3 | 40 | 1–40 → `config.py:3–42` | 네이버 요청 헤더, API 주소 및 수집 설정 이동. |
| 4 | CELL 4 | 152 | 1–152 → `collector.py:7–158` | LLM 검색어 생성, 네이버 검색 유틸 이동. |
| 5 | CELL 5 | 93 | 1–93 → `collector.py:160–252` | HTML 다운로드·메타데이터 추출·기사 구성 이동. |
| 6 | CELL 6 | 144 | 1–144 → `preprocessor.py:5–148` | 정제 규칙, 개인정보 제거, 본문 정제 함수 이동. |
| 7 | CELL 7 | 14 | 1–14 → `preprocessor.py:150–163` | 정제 결과 필수값 검증 이동. |
| 8 | CELL 8 | 109 | 1–109 → `collector.py:254–362` | 관련 기사 수집·재사용 처리 이동. |
| 9 | CELL 9 | 11 | 1–11 → `collector.py:364–374` | 질문 기반 수집 진입 함수 이동. |
| 10 | Markdown | 2 | `run.ipynb` 셀 3 | 원문 동일 |
| 11 | DB 연결 클래스 (번호 없음) | 22 | 1–22 → `connection.py:4–25` | DB 연결 클래스 정의 이동. |
| 12 | DB 연결 객체/설정 (번호 없음) | 10 | 1–10 → `connection.py:27–36` | DB 연결 객체 및 모델/청킹 설정 ID 이동. |
| 13 | CELL 10 | 10 | 1–10 → `embedder.py:4–13` | BGE-M3 모델 생성 함수 이동. |
| 14 | CELL 11 | 310 | 1–310 → `chunker.py:4–313` | 청킹 설정 및 의미 기반 청킹 클래스 이동. |
| 15 | CELL 12 | 78 | 1–78 → `embedder.py:15–92` | 청크 임베딩 및 FAISS 인덱스 생성 이동. |
| 16 | CELL 13 | 95 | 1–95 → `store.py:4–98` | Neon PostgreSQL 저장 SQL/클래스 이동. |
| 17 | CELL 14 | 54 | 1–54 → `loader.py:5–58` | 수동 DB 저장본 조회 및 FAISS 복원 클래스 이동. |
| 18 | Markdown | 1 | `run.ipynb` 셀 4 | 원문 동일 |
| 19 | CELL 15 | 177 | 1–177 → `vector_search.py:5–181` | FAISS 메모리 검색 및 pgvector DB 검색 이동. |
| 20 | Markdown | 1 | `run.ipynb` 셀 5 | 원문 동일 |
| 21 | Markdown | 7 | `run.ipynb` 셀 6 | 원문 동일 |
| 22 | CELL 16 | 94 | 1–94 → `prompts.py:4–97` | LLM 모델·프롬프트·인용 정규식 설정 이동. |
| 23 | CELL 17 | 131 | 1–131 → `prompts.py:99–229` | 검색 결과 정규화·출처 병합·프롬프트 구성 이동. |
| 24 | CELL 18 | 66 | 1–66 → `validator.py:4–69` | 답변 자동 검증·공개 출처 구성 이동. |
| 25 | CELL 19 | 180 | 1–180 → `generator.py:6–185` | GPU 측정·RAGGenerator 클래스 이동. |
| 26 | Markdown | 1 | `run.ipynb` 셀 7 | 원문 동일 |
| 27 | CELL 20 | 23 | 1–16 → `generator.py:196–210`<br>17–23 → `generator.py:215–221` (+4칸) | 생성기 사전 적재 실행문을 load_generator()로 감싸고 노트북에서 호출. |
| 28 | Markdown | 2 | `run.ipynb` 셀 9 | 원문 동일 |
| 29 | CELL 21 | 220 | 1–82 → `pipeline.py:7–86`<br>83–116 → `repository.py:5–37`<br>117–220 → `pipeline.py:90–193` | VectorRepository를 분리하고 나머지 파이프라인을 이동. |
| 30 | Markdown | 1 | `run.ipynb` 셀 10 | 원문 동일 |
| 31 | CELL 22 | 39 | 1–39 → `github.py:1–39` | 주석 처리 상태인 GitHub 연결 코드 원문 이동. |
| 32 | CELL 23 | 1004 | 1–11 → `api.py:12–21`<br>12–571 → `ui.py:3–562`<br>572–585 → `api.py:24–35`<br>586–600 → `api.py:391–405` (+4칸)<br>603–607 → `api.py:40–42`<br>608–613 → `generator.py:187–192`<br>616–642 → `api.py:46–71`<br>643–648 → `api.py:406–411` (+4칸)<br>650–652 → `api.py:413–415` (+4칸)<br>654–659 → `api.py:75–79`<br>660–661 → `api.py:416–417` (+4칸)<br>664–967 → `api.py:84–385`<br>968–1004 → `main.py:11–47` (+4칸) | HTML, API, 공유 생성기, 실행부로 분리. 초기화 및 서버 실행문에 함수 경계 추가. |
| 33 | Markdown | 3 | `run.ipynb` 셀 12 | 원문 동일 |
| 34 | Markdown | 2 | `run.ipynb` 셀 13 | 원문 동일 |
| 35 | CELL 23-1 | 2 | `run.ipynb` 셀 14 | 원문 동일 |
| 36 | CELL 23-2 | 2 | `run.ipynb` 셀 15 | 원문 동일 |
| 37 | CELL 23-3 | 2 | `run.ipynb` 셀 16 | 원문 동일 |

※ 범위는 비공백 시작·끝 행을 기준으로 합니다. 빈 줄 위치는 분리 과정에서 달라질 수 있습니다.

## 3. 함수·클래스 단위 전수 대응표

클래스 전체, 클래스 내부 메서드 및 중첩 함수까지 포함합니다. AST 일치는 정의·인자·실행문·리터럴·데코레이터가 같다는 뜻입니다. 전역 참조의 실행 환경까지 동일하다는 뜻은 아닙니다.

### CELL 2 (실제 셀 2)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `Article` | 48–56 | `models.py:6–14` (`Article`) | AST 동일 |

### CELL 4 (실제 셀 4)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `_llm_build_queries` | 15–31 | `collector.py:21–37` (`_llm_build_queries`) | AST 동일 |
| `build_search_plan` | 34–55 | `collector.py:40–61` (`build_search_plan`) | AST 동일 |
| `_RelatedNewsAPIError` | 59–62 | `collector.py:65–68` (`_RelatedNewsAPIError`) | AST 동일 |
| `_RelatedNewsAPIError.__init__` | 60–62 | `collector.py:66–68` (`_RelatedNewsAPIError.__init__`) | AST 동일 |
| `_related_normalize_text` | 65–66 | `collector.py:71–72` (`_related_normalize_text`) | AST 동일 |
| `_related_search_text` | 70–72 | `collector.py:76–78` (`_related_search_text`) | AST 동일 |
| `_related_naver_url` | 76–104 | `collector.py:82–110` (`_related_naver_url`) | AST 동일 |
| `_related_api_headers` | 107–118 | `collector.py:113–124` (`_related_api_headers`) | AST 동일 |
| `_related_search_api` | 121–152 | `collector.py:127–158` (`_related_search_api`) | AST 동일 |

### CELL 5 (실제 셀 5)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `_naver_press` | 5–12 | `collector.py:164–171` (`_naver_press`) | AST 동일 |
| `_fetch_html` | 16–26 | `collector.py:175–185` (`_fetch_html`) | AST 동일 |
| `_meta` | 30–33 | `collector.py:189–192` (`_meta`) | AST 동일 |
| `extract_from_url` | 38–93 | `collector.py:197–252` (`extract_from_url`) | AST 동일 |

### CELL 6 (실제 셀 6)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `clean_news_body` | 48–134 | `preprocessor.py:52–138` (`clean_news_body`) | AST 동일 |
| `clean_news_body.note` | 56–58 | `preprocessor.py:60–62` (`clean_news_body.note`) | AST 동일 |
| `_apply_cleaning` | 137–140 | `preprocessor.py:141–144` (`_apply_cleaning`) | AST 동일 |
| `is_boilerplate` | 143–144 | `preprocessor.py:147–148` (`is_boilerplate`) | AST 동일 |

### CELL 7 (실제 셀 7)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `validate_record_object` | 7–14 | `preprocessor.py:156–163` (`validate_record_object`) | AST 동일 |

### CELL 8 (실제 셀 8)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `collect_naver_related_articles` | 4–109 | `collector.py:257–362` (`collect_naver_related_articles`) | AST 동일 |
| `collect_naver_related_articles._prefetch` | 63–67 | `collector.py:316–320` (`collect_naver_related_articles._prefetch`) | AST 동일 |

### CELL 9 (실제 셀 9)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `collect_articles` | 3–11 | `collector.py:366–374` (`collect_articles`) | AST 동일 |

### DB 연결 클래스 (번호 없음) (실제 셀 11)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `DatabaseConnectionManager` | 7–22 | `connection.py:10–25` (`DatabaseConnectionManager`) | AST 동일 |
| `DatabaseConnectionManager.__init__` | 9–16 | `connection.py:12–19` (`DatabaseConnectionManager.__init__`) | AST 동일 |
| `DatabaseConnectionManager.connect` | 19–22 | `connection.py:22–25` (`DatabaseConnectionManager.connect`) | AST 동일 |

### CELL 10 (실제 셀 13)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `create_model` | 3–10 | `embedder.py:6–13` (`create_model`) | AST 동일 |

### CELL 11 (실제 셀 14)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `ChunkConfig` | 59–68 | `chunker.py:62–71` (`ChunkConfig`) | AST 동일 |
| `ArticleChunker` | 71–310 | `chunker.py:74–313` (`ArticleChunker`) | AST 동일 |
| `ArticleChunker.__init__` | 74–78 | `chunker.py:77–81` (`ArticleChunker.__init__`) | AST 동일 |
| `ArticleChunker.chunk` | 80–85 | `chunker.py:83–88` (`ArticleChunker.chunk`) | AST 동일 |
| `ArticleChunker.__token_count` | 89–91 | `chunker.py:92–94` (`ArticleChunker.__token_count`) | AST 동일 |
| `ArticleChunker.__split_sentences` | 93–97 | `chunker.py:96–100` (`ArticleChunker.__split_sentences`) | AST 동일 |
| `ArticleChunker.__split_to_fit` | 99–118 | `chunker.py:102–121` (`ArticleChunker.__split_to_fit`) | AST 동일 |
| `ArticleChunker.__tail_within_budget` | 120–134 | `chunker.py:123–137` (`ArticleChunker.__tail_within_budget`) | AST 동일 |
| `ArticleChunker.__chunk_article` | 136–310 | `chunker.py:139–313` (`ArticleChunker.__chunk_article`) | AST 동일 |

### CELL 12 (실제 셀 15)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `ChunkEmbedder` | 30–78 | `embedder.py:44–92` (`ChunkEmbedder`) | AST 동일 |
| `ChunkEmbedder.__init__` | 33–38 | `embedder.py:47–52` (`ChunkEmbedder.__init__`) | AST 동일 |
| `ChunkEmbedder.embed` | 40–78 | `embedder.py:54–92` (`ChunkEmbedder.embed`) | AST 동일 |

### CELL 13 (실제 셀 16)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `VectorStoreManager` | 22–94 | `store.py:25–97` (`VectorStoreManager`) | AST 동일 |
| `VectorStoreManager.save` | 25–94 | `store.py:28–97` (`VectorStoreManager.save`) | AST 동일 |

### CELL 14 (실제 셀 17)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `VectorLoadManager` | 14–54 | `loader.py:18–58` (`VectorLoadManager`) | AST 동일 |
| `VectorLoadManager.load` | 17–54 | `loader.py:21–58` (`VectorLoadManager.load`) | AST 동일 |

### CELL 15 (실제 셀 19)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `VectorSearchManager` | 27–177 | `vector_search.py:31–181` (`VectorSearchManager`) | AST 동일 |
| `VectorSearchManager.__init__` | 30–33 | `vector_search.py:34–37` (`VectorSearchManager.__init__`) | AST 동일 |
| `VectorSearchManager.search` | 35–129 | `vector_search.py:39–133` (`VectorSearchManager.search`) | AST 동일 |
| `VectorSearchManager.search_db` | 131–177 | `vector_search.py:135–181` (`VectorSearchManager.search_db`) | AST 동일 |

### CELL 17 (실제 셀 23)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `normalize_url` | 14–26 | `prompts.py:112–124` (`normalize_url`) | AST 동일 |
| `normalize_chunks` | 29–51 | `prompts.py:127–149` (`normalize_chunks`) | AST 동일 |
| `group_sources` | 54–95 | `prompts.py:152–193` (`group_sources`) | AST 동일 |
| `build_prompt` | 98–131 | `prompts.py:196–229` (`build_prompt`) | AST 동일 |
| `build_prompt.block` | 103–120 | `prompts.py:201–218` (`build_prompt.block`) | AST 동일 |

### CELL 18 (실제 셀 24)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `numbers` | 14–20 | `validator.py:17–23` (`numbers`) | AST 동일 |
| `validate_answer` | 23–60 | `validator.py:26–63` (`validate_answer`) | AST 동일 |
| `public_sources` | 63–66 | `validator.py:66–69` (`public_sources`) | AST 동일 |

### CELL 19 (실제 셀 25)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `gpu_memory_used_mb` | 18–36 | `generator.py:23–41` (`gpu_memory_used_mb`) | AST 동일 |
| `RAGGenerator` | 38–180 | `generator.py:43–185` (`RAGGenerator`) | AST 동일 |
| `RAGGenerator.__init__` | 41–47 | `generator.py:46–52` (`RAGGenerator.__init__`) | AST 동일 |
| `RAGGenerator._load` | 49–65 | `generator.py:54–70` (`RAGGenerator._load`) | AST 동일 |
| `RAGGenerator._generate` | 67–127 | `generator.py:72–132` (`RAGGenerator._generate`) | AST 동일 |
| `RAGGenerator._generate.sample_gpu_memory` | 88–94 | `generator.py:93–99` (`RAGGenerator._generate.sample_gpu_memory`) | AST 동일 |
| `RAGGenerator.create_response` | 129–166 | `generator.py:134–171` (`RAGGenerator.create_response`) | AST 동일 |
| `RAGGenerator.create_plain_response` | 168–180 | `generator.py:173–185` (`RAGGenerator.create_plain_response`) | AST 동일 |

### CELL 20 (실제 셀 27)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `_fileno_fallback` | 11–15 | `generator.py:206–210` (`_fileno_fallback`) | AST 동일 |

### CELL 21 (실제 셀 29)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `_noop` | 19–21 | `pipeline.py:25–27` (`_noop`) | AST 동일 |
| `CollectResult` | 26–30 | `pipeline.py:32–36` (`CollectResult`) | AST 동일 |
| `article_key` | 33–36 | `pipeline.py:39–42` (`article_key`) | AST 동일 |
| `ArticleSource` | 39–43 | `pipeline.py:45–49` (`ArticleSource`) | AST 동일 |
| `ArticleSource.collect` | 43 | `pipeline.py:49` (`ArticleSource.collect`) | AST 동일 |
| `NaverNewsSource` | 46–64 | `pipeline.py:52–70` (`NaverNewsSource`) | AST 동일 |
| `NaverNewsSource.__init__` | 49–50 | `pipeline.py:55–56` (`NaverNewsSource.__init__`) | AST 동일 |
| `NaverNewsSource.collect` | 52–64 | `pipeline.py:58–70` (`NaverNewsSource.collect`) | AST 동일 |
| `apply_cleaners` | 70–80 | `pipeline.py:76–86` (`apply_cleaners`) | AST 동일 |
| `VectorRepository` | 84–115 | `repository.py:6–37` (`VectorRepository`) | AST 동일 |
| `VectorRepository.__init__` | 92–94 | `repository.py:14–16` (`VectorRepository.__init__`) | AST 동일 |
| `VectorRepository.known_article_ids` | 96–109 | `repository.py:18–31` (`VectorRepository.known_article_ids`) | AST 동일 |
| `VectorRepository.add` | 111–115 | `repository.py:33–37` (`VectorRepository.add`) | AST 동일 |
| `IngestResult` | 119–123 | `pipeline.py:92–96` (`IngestResult`) | AST 동일 |
| `EvidencePipeline` | 126–207 | `pipeline.py:99–180` (`EvidencePipeline`) | AST 동일 |
| `EvidencePipeline.__init__` | 132–137 | `pipeline.py:105–110` (`EvidencePipeline.__init__`) | AST 동일 |
| `EvidencePipeline.ingest` | 140–173 | `pipeline.py:113–146` (`EvidencePipeline.ingest`) | AST 동일 |
| `EvidencePipeline.run` | 175–207 | `pipeline.py:148–180` (`EvidencePipeline.run`) | AST 동일 |

### CELL 23 (실제 셀 32)

| 원본 정의 | 원본 줄 | 이동 후 위치 | 비교 |
|---|---|---|---|
| `AskInput` | 3–6 | `api.py:14–17` (`AskInput`) | AST 동일 |
| `_set` | 603–605 | `api.py:40–42` (`_set`) | AST 동일 |
| `_get_generator` | 608–613 | `generator.py:187–192` (`_get_generator`) | AST 동일 |
| `_fmt_date` | 616–619 | `api.py:46–49` (`_fmt_date`) | AST 동일 |
| `_build_pipeline` | 623–641 | `api.py:53–71` (`_build_pipeline`) | AST 동일 |
| `freeze_db_snapshot` | 654–658 | `api.py:75–79` (`freeze_db_snapshot`) | AST 동일 |
| `_answer_db_only` | 664–675 | `api.py:84–95` (`_answer_db_only`) | AST 동일 |
| `_db_only_payload` | 678–684 | `api.py:98–104` (`_db_only_payload`) | AST 동일 |
| `_collect_evidence` | 687–704 | `api.py:107–124` (`_collect_evidence`) | AST 동일 |
| `_collect_evidence.progress` | 694–696 | `api.py:114–116` (`_collect_evidence.progress`) | AST 동일 |
| `_answer_question` | 706–731 | `api.py:126–151` (`_answer_question`) | AST 동일 |
| `_judge_claim` | 776–798 | `api.py:196–218` (`_judge_claim`) | AST 동일 |
| `_run_job` | 801–822 | `api.py:221–242` (`_run_job`) | AST 동일 |
| `_worker` | 825–838 | `api.py:245–258` (`_worker`) | AST 동일 |
| `_answer_lines` | 842–856 | `api.py:262–276` (`_answer_lines`) | AST 동일 |
| `_to_ui_payload` | 859–916 | `api.py:279–336` (`_to_ui_payload`) | AST 동일 |
| `_to_ui_payload.snippet` | 864–867 | `api.py:284–287` (`_to_ui_payload.snippet`) | AST 동일 |
| `index` | 923–925 | `api.py:343–345` (`index`) | AST 동일 |
| `all_errors` | 929–932 | `api.py:349–352` (`all_errors`) | AST 동일 |
| `ask` | 936–950 | `api.py:356–370` (`ask`) | AST 동일 |
| `ask_status` | 954–959 | `api.py:374–379` (`ask_status`) | AST 동일 |
| `db_freeze` | 963–965 | `api.py:383–385` (`db_freeze`) | AST 동일 |

## 4. 코드 단위 실제 추가·변경 사항

이 절은 원본과 대응하지 않는 **모든 비공백 .py 행**을 기록합니다. 기존 코드를 다른 위치로 옮긴 것은 삭제·재작성으로 계산하지 않습니다.

### 4.1 모듈별 추가 import와 연결 코드

#### `__init__.py`

빈 패키지 인식 파일 신규 생성.

추가된 비공백 소스 행 없음.

#### `api.py`

API에 필요한 공통 라이브러리, 청킹·임베딩·파이프라인·저장소·검색 객체, 공유 생성기, 인용 정규식, HTML을 명시적으로 가져옵니다. 초기화 실행문을 initialize()로 묶어 모듈 import와 서비스 초기화를 분리합니다.

추가 위치: 1–10행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .common import BaseModel, FastAPI, HTMLResponse, HTTPException, JSONResponse, queue, re, time, traceback, uuid
from .chunker import ArticleChunker, ChunkConfig
from .embedder import ChunkEmbedder, create_model
from .pipeline import EvidencePipeline, NaverNewsSource
from .repository import VectorRepository
from .vector_search import VectorSearchManager
from .generator import _get_generator
from .prompts import CITATION, CITATION_BLOCK
from .ui import HTML
````

추가 위치: 389–390행 (원본 대응 행 없음).
````python
def initialize():
    global jobs, query_cache, related_articles, _job_queue, pipeline, repository, vector_store, vector_search_manager, DB_SNAPSHOT_IDS
````

#### `chunker.py`

공통 dataclass, NumPy, 정규식 참조를 연결합니다.

추가 위치: 1–2행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .common import dataclass, np, re
````

#### `collector.py`

수집에 필요한 공통 라이브러리, Article, 수집 설정, 정제·검증 함수 참조를 연결합니다.

추가 위치: 1–5행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .common import htmlmod, normalize, parse_qs, re, requests, time, urlparse, userdata, BeautifulSoup, ThreadPoolExecutor, hashlib
from .models import Article
from .config import HEADERS, NAVER_BODY_SELECTOR, NAVER_RELATED_API_URL, RELATED_NEWS_CONFIG
from .preprocessor import _apply_cleaning, validate_record_object
````

#### `common.py`

CELL 2의 공통 import·환경 설정 유지.

추가된 비공백 소스 행 없음.

#### `config.py`

지연 타입 힌트 동작을 모듈에서도 유지합니다.

추가 위치: 1행 (원본 대응 행 없음).
````python
from __future__ import annotations
````

#### `connection.py`

Colab userdata 참조를 연결해 기존 DB Secrets 읽기 유지.

추가 위치: 1–2행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .common import userdata
````

#### `embedder.py`

SentenceTransformer, FAISS, NumPy 참조 연결.

추가 위치: 1–2행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .common import SentenceTransformer, faiss, np
````

#### `generator.py`

생성 설정·프롬프트 구성 및 검증 함수, 시간·스레드 라이브러리 참조 연결. 사전 적재 실행부를 호출 가능한 함수로 묶습니다.

추가 위치: 1–4행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .common import threading, time
from .prompts import INSUFFICIENT, MAX_MODEL_LEN, MAX_NEW_TOKENS, MODEL_NAME, MODEL_REVISION, PLAIN_SYSTEM_PROMPT, SYSTEM_PROMPT, build_prompt, group_sources, normalize_chunks
from .validator import public_sources, validate_answer
````

추가 위치: 213–214행 (원본 대응 행 없음).
````python
def load_generator():
    global generator
````

#### `github.py`

기존 코드 전부 주석 처리 상태로 이동.

추가된 비공백 소스 행 없음.

#### `loader.py`

FAISS 복원과 DB 연결/설정/시간대 참조 연결.

추가 위치: 1–3행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .common import faiss, np
from .connection import DATABASE, SERVICE_CONFIG_ID, SERVICE_MODEL_ID, ZoneInfo
````

#### `main.py`

서버 라이브러리와 api 연결, run() 및 모듈 직접 실행 진입점 추가.

추가 위치: 1–4행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .common import Path, ngrok, threading, time, userdata, uvicorn
from .generator import load_generator
from . import api
````

추가 위치: 6–9행 (원본 대응 행 없음).
````python
def run():
    global server
    api.initialize()
    from .api import app, _worker, _job_queue
````

추가 위치: 49–51행 (원본 대응 행 없음).
````python
if __name__ == "__main__":
    load_generator()
    run()
````

#### `models.py`

Article의 dataclass, field, Optional 참조 연결.

추가 위치: 1–2행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .common import Optional, dataclass, field
````

#### `pipeline.py`

공통 추상 클래스·타입·데이터 클래스·오류 처리, collect_articles, 공유 생성기 및 저장소 참조 연결.

추가 위치: 1–5행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .common import ABC, Callable, Optional, abstractmethod, dataclass, field, traceback
from .collector import collect_articles
from .generator import _get_generator
from .repository import VectorRepository
````

#### `preprocessor.py`

HTML 디코딩·정규식·타입 및 Article 참조 연결.

추가 위치: 1–3행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .common import htmlmod, re, Any
from .models import Article
````

#### `prompts.py`

정규식·URL 처리 함수 참조 연결.

추가 위치: 1–2행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .common import re, parse_qsl, urlencode, urlsplit, urlunsplit
````

#### `repository.py`

DB 연결 및 설정 ID, 저장 클래스 참조 연결.

추가 위치: 1–3행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .connection import DATABASE, SERVICE_CONFIG_ID, SERVICE_MODEL_ID
from .store import VectorStoreManager
````

#### `store.py`

DB 연결 및 설정 ID, 날짜·시간대 참조 연결.

추가 위치: 1–2행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .connection import DATABASE, SERVICE_CONFIG_ID, SERVICE_MODEL_ID, ZoneInfo, datetime
````

#### `ui.py`

HTML은 그대로 이동.

추가 위치: 1행 (원본 대응 행 없음).
````python
from __future__ import annotations
````

#### `validator.py`

프롬프트 모듈의 인용·숫자 검사 정규식과 근거 부족 문구 참조 연결.

추가 위치: 1–2행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .prompts import CITATION, CITATION_BLOCK, CITATION_LIKE, INSUFFICIENT, NUMBER
````

#### `vector_search.py`

FAISS·NumPy 및 DB 연결/설정/시간대 참조 연결.

추가 위치: 1–3행 (원본 대응 행 없음).
````python
from __future__ import annotations
from .common import faiss, np
from .connection import DATABASE, SERVICE_CONFIG_ID, SERVICE_MODEL_ID, ZoneInfo
````

### 4.2 CELL 20 → generator.py: 생성기 적재 실행부

원본 실제 셀 27의 17–23행:
````python
# 표준 출력(stdout)은 파일 디스크립터 1번, 표준 오류(stderr)는 2번이 관례적인 번호다.
_fileno_fallback(sys.stdout, 1)
_fileno_fallback(sys.stderr, 2)

# 1) RAGGenerator()로 객체만 만들고(지연 로딩), 2) _load()로 vLLM 엔진과 토크나이저를 GPU에 즉시 적재한다.
# 결과는 전역 변수 generator에 저장되며, 서버 셀의 _get_generator()가 이 객체를 재사용한다.
generator = RAGGenerator(); generator._load()
````

결과 `generator.py` 213–221행:
````python
def load_generator():
    global generator
    # 표준 출력(stdout)은 파일 디스크립터 1번, 표준 오류(stderr)는 2번이 관례적인 번호다.
    _fileno_fallback(sys.stdout, 1)
    _fileno_fallback(sys.stderr, 2)

    # 1) RAGGenerator()로 객체만 만들고(지연 로딩), 2) _load()로 vLLM 엔진과 토크나이저를 GPU에 즉시 적재한다.
    # 결과는 전역 변수 generator에 저장되며, 서버 셀의 _get_generator()가 이 객체를 재사용한다.
    generator = RAGGenerator(); generator._load()
````

기존 실행문·주석은 유지하고 4칸 들여쓰기하여 새 함수에 배치했습니다. `global generator`로 모듈 전역을 사용합니다. 원본과 달리 import만 해서는 이 사전 적재 코드가 실행되지 않습니다. `load_generator()`를 반복 호출하면 원본 셀 재실행처럼 새 생성기를 만들고 적재합니다.

### 4.3 CELL 23 → generator.py: `_get_generator()` 이동

원본 608–613행 → `generator.py` 187–192행. 코드 동일:
````python
def _get_generator():
    """CELL 19에서 만든 generator를 재사용하고, 없으면 새로 만든다(모델은 첫 생성 때 적재)."""
    global generator
    if globals().get("generator") is None:
        generator = RAGGenerator()   # 답변 생성기(vLLM 기반) 생성
    return generator
````

원래는 노트북 전역 `generator`를 읽었으나 이제 `generator.py` 전역을 읽습니다. API와 NaverNewsSource가 같은 함수 객체를 import하여 동일한 생성기를 참조합니다.

### 4.4 CELL 23 → api.py: 초기화 실행부

원본 초기화 관련 실행문은 셀 실행 시 바로 수행되었습니다. 다음 4개 블록을 이동했습니다.

원본 586–600행:
````python
# ──────────────── 작업 큐: GPU를 쓰는 모든 처리는 모델을 적재한 메인 스레드에서 순서대로 (셀 맨 아래 참고) ────────────────

# 작업 상태 저장소. {job_id: {"status", "percent", "stage", "error", "result", ...}}
# 프론트엔드가 /api/ask/status/{job_id}를 폴링해서 진행률을 읽어가는 곳입니다.
jobs = {}

# 질문별 수집 결과 캐시. 셀을 다시 실행해도 기존 캐시를 유지하려고 globals()에서 먼저 찾습니다.
query_cache = globals().get("query_cache") or {}   # {질문 ID: 수집 결과 요약} 같은 질문은 네이버 재수집 생략

# 이번 세션에서 사용된 관련 기사 목록(누적). 이미 있으면 덮어쓰지 않습니다.
if "related_articles" not in globals():
    related_articles = []

# 작업 큐: API 스레드가 작업을 넣고, 메인 스레드의 _worker가 하나씩 꺼내 처리합니다.
_job_queue = queue.Queue()
````

원본 643–648행:
````python
pipeline = _build_pipeline()
repository = pipeline.repository
vector_store = repository.store                            # 다른 셀이 쓰는 전역과 동기화

# 벡터 검색 객체 생성
vector_search_manager = VectorSearchManager(model)
````

원본 650–652행:
````python
# ── DB 전용 RAG: 최신 수집 없이, 서버 시작 시점까지 쌓인 기사로만 답한다 ──
# 고정된 기사 ID 집합. None이면 제한 없이 DB 전체를 검색한다는 뜻.
DB_SNAPSHOT_IDS = None
````

원본 660–661행:
````python
# 서버 시작 시점의 DB 상태를 스냅샷으로 고정하고 건수를 출력
print(f"DB 스냅샷 기사 {freeze_db_snapshot()}건 고정")
````

결과 `api.py` 389–417행 전체:
````python
def initialize():
    global jobs, query_cache, related_articles, _job_queue, pipeline, repository, vector_store, vector_search_manager, DB_SNAPSHOT_IDS
    # ──────────────── 작업 큐: GPU를 쓰는 모든 처리는 모델을 적재한 메인 스레드에서 순서대로 (셀 맨 아래 참고) ────────────────

    # 작업 상태 저장소. {job_id: {"status", "percent", "stage", "error", "result", ...}}
    # 프론트엔드가 /api/ask/status/{job_id}를 폴링해서 진행률을 읽어가는 곳입니다.
    jobs = {}

    # 질문별 수집 결과 캐시. 셀을 다시 실행해도 기존 캐시를 유지하려고 globals()에서 먼저 찾습니다.
    query_cache = globals().get("query_cache") or {}   # {질문 ID: 수집 결과 요약} 같은 질문은 네이버 재수집 생략

    # 이번 세션에서 사용된 관련 기사 목록(누적). 이미 있으면 덮어쓰지 않습니다.
    if "related_articles" not in globals():
        related_articles = []

    # 작업 큐: API 스레드가 작업을 넣고, 메인 스레드의 _worker가 하나씩 꺼내 처리합니다.
    _job_queue = queue.Queue()
    pipeline = _build_pipeline()
    repository = pipeline.repository
    vector_store = repository.store                            # 다른 셀이 쓰는 전역과 동기화

    # 벡터 검색 객체 생성
    vector_search_manager = VectorSearchManager(model)

    # ── DB 전용 RAG: 최신 수집 없이, 서버 시작 시점까지 쌓인 기사로만 답한다 ──
    # 고정된 기사 ID 집합. None이면 제한 없이 DB 전체를 검색한다는 뜻.
    DB_SNAPSHOT_IDS = None
    # 서버 시작 시점의 DB 상태를 스냅샷으로 고정하고 건수를 출력
    print(f"DB 스냅샷 기사 {freeze_db_snapshot()}건 고정")
````

`global` 선언으로 초기화한 상태를 API의 기존 함수가 읽을 수 있습니다. `_build_pipeline()`의 기존 내부 로직(모델 생성·repository 재사용·설정 선택), `freeze_db_snapshot()` 내부 로직은 변경하지 않았습니다. 다만 `app = FastAPI()`와 라우트 등록은 import 때 수행되고, 모델·큐·스냅샷 초기화는 `initialize()` 호출 시점으로 이동했습니다.

### 4.5 CELL 23 → main.py: 서버 실행부

원본 968–1004행:
````python
# ──────────────── 서버 실행 및 ngrok 터널링 ────────────────
# 셀을 다시 실행했을 때 이전 서버가 남아 있으면 종료시켜 포트 충돌을 막는다
_prev = globals().get("server")
if _prev is not None:
    _prev.should_exit = True
    time.sleep(1)

# uvicorn 서버를 만들고 별도 스레드에서 실행 (메인 스레드는 GPU 워커용으로 비워둠)
server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=8000, log_level="warning"))
threading.Thread(target=server.run, daemon=True).start()

###
if not Path("~/.config/ngrok/ngrok.yml").expanduser().exists():
    ngrok.set_auth_token(userdata.get("NGROK_TOKEN"))        # 반드시 본인토큰으로 적어서 사용해주세요.
###

ngrok.set_auth_token(userdata.get("NGROK_TOKEN"))        # 반드시 본인토큰으로 적어서 사용해주세요.

for t in ngrok.get_tunnels():                            # 기존 터널이 있으면 모두 닫고 새로 연결
    ngrok.disconnect(t.public_url)
tunnel = ngrok.connect(8000)                             # 8000 포트를 외부 공개 URL로 연결
print("접속 주소:", tunnel.public_url)
print("서버 실행 중입니다. 이 셀은 계속 실행 상태로 두세요. 종료하려면 셀의 ■ 중지 버튼을 누르세요.")

# GPU 작업(임베딩·vLLM 생성)은 모델을 적재한 메인 스레드에서 처리합니다.
# vLLM이 프로세스 안에서 실행 중이라(멀티프로세싱 꺼짐) 다른 스레드에서 호출하면 CUDA 오류가 날 수 있습니다.
try:
    _worker(_job_queue)          # 여기서 블로킹: 셀이 계속 실행 상태로 유지됨
except KeyboardInterrupt:        # ■ 중지 버튼을 누르면 정상 종료 경로로 진입
    pass
finally:
    server.should_exit = True    # uvicorn 서버 종료 신호
    try:
        ngrok.disconnect(tunnel.public_url)   # 터널 해제
    except Exception:
        pass
    print("서버를 종료했습니다.")
````

결과 `main.py` 전체(1–51행):
````python
from __future__ import annotations
from .common import Path, ngrok, threading, time, userdata, uvicorn
from .generator import load_generator
from . import api

def run():
    global server
    api.initialize()
    from .api import app, _worker, _job_queue

    # ──────────────── 서버 실행 및 ngrok 터널링 ────────────────
    # 셀을 다시 실행했을 때 이전 서버가 남아 있으면 종료시켜 포트 충돌을 막는다
    _prev = globals().get("server")
    if _prev is not None:
        _prev.should_exit = True
        time.sleep(1)

    # uvicorn 서버를 만들고 별도 스레드에서 실행 (메인 스레드는 GPU 워커용으로 비워둠)
    server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=8000, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()

    ###
    if not Path("~/.config/ngrok/ngrok.yml").expanduser().exists():
        ngrok.set_auth_token(userdata.get("NGROK_TOKEN"))        # 반드시 본인토큰으로 적어서 사용해주세요.
    ###

    ngrok.set_auth_token(userdata.get("NGROK_TOKEN"))        # 반드시 본인토큰으로 적어서 사용해주세요.

    for t in ngrok.get_tunnels():                            # 기존 터널이 있으면 모두 닫고 새로 연결
        ngrok.disconnect(t.public_url)
    tunnel = ngrok.connect(8000)                             # 8000 포트를 외부 공개 URL로 연결
    print("접속 주소:", tunnel.public_url)
    print("서버 실행 중입니다. 이 셀은 계속 실행 상태로 두세요. 종료하려면 셀의 ■ 중지 버튼을 누르세요.")

    # GPU 작업(임베딩·vLLM 생성)은 모델을 적재한 메인 스레드에서 처리합니다.
    # vLLM이 프로세스 안에서 실행 중이라(멀티프로세싱 꺼짐) 다른 스레드에서 호출하면 CUDA 오류가 날 수 있습니다.
    try:
        _worker(_job_queue)          # 여기서 블로킹: 셀이 계속 실행 상태로 유지됨
    except KeyboardInterrupt:        # ■ 중지 버튼을 누르면 정상 종료 경로로 진입
        pass
    finally:
        server.should_exit = True    # uvicorn 서버 종료 신호
        try:
            ngrok.disconnect(tunnel.public_url)   # 터널 해제
        except Exception:
            pass
        print("서버를 종료했습니다.")

if __name__ == "__main__":
    load_generator()
    run()
````

서버·ngrok·워커 실행부는 4칸 들여쓰기로 run()에 배치되었습니다. `api.initialize()` 뒤 `_job_queue`를 import하는 것은 초기화 완료된 큐를 가져오기 위해서입니다. `server`는 main.py 모듈 전역으로 유지되어 재실행 시 이전 서버에 종료 신호를 보냅니다. 직접 모듈 실행 시 `load_generator()` 다음 `run()`을 호출하는 진입점도 추가되었습니다.

### 4.6 run.ipynb: 새로운 실행 셀

새 마크다운 셀 1:
````markdown
# VeriFive 실행

기존 GitHub 연동 폴더에서 `verifive/`와 이 노트북이 함께 있는 디렉터리를 작업 디렉터리로 사용합니다. 첫 번째 코드 셀은 원본 설치 셀입니다.
````

실제 셀 8 — 기존 CELL 20의 사전 적재 실행부 대체:
````python
from verifive.generator import load_generator
load_generator()
````

실제 셀 11 — 기존 CELL 23의 서비스 실행부 대체:
````python
from verifive.main import run
run()
````

설치 명령, 기존 마크다운 9개, 토큰 복구 셀 3개는 그대로 유지되었습니다. 원본 노트북의 실행 결과(출력·실행 횟수)는 옮기지 않았습니다. ZIP 내부 README.md는 실행 방법과 분리 위치를 설명하는 신규 문서이며 실행 로직이 아닙니다.

## 5. 실행 구조 변화 및 유의사항

| 기존 | 모듈화 후 | 영향 |
|---|---|---|
| 노트북 전역 import | common.py 및 각 모듈의 명시적 import | 각 모듈에서 필요한 이름을 사용할 수 있음. common.py는 여전히 Colab 및 GPU 관련 패키지를 import함. |
| 노트북 전역 generator | generator.py의 generator | api/pipeline은 동일 생성기 접근 함수 공유. 노트북에 generator를 따로 정의해도 자동 공유되지 않음. |
| 노트북 전역 DATABASE | connection.py의 DATABASE | store, loader, repository, vector_search가 동일 연결 관리자 객체를 참조. 접속 설정과 SQL 변경 없음. |
| 노트북 전역 model, repository, CONFIG | api.py의 모듈 전역 | 기존 globals() 재사용 범위가 노트북에서 api 모듈로 달라짐. 별도 셀에서 설정한 CONFIG는 자동 전달되지 않음. |
| 셀 실행 시 작업 큐/파이프라인/스냅샷 구성 | api.initialize() | run() 호출 전에는 일부 API 상태 변수가 준비되지 않음. API 객체만 import하여 서버를 시작하면 기존 실행 흐름을 보장하지 못함. |
| 노트북 전역 server | main.py의 server | 기존 서버 종료 검사도 main 모듈 범위로 달라짐. |
| 셀 실행 순서에 따른 전역 재정의 | Python import 캐시 | 파일을 수정해도 이미 import된 클래스/함수가 자동 교체되지 않음. 일관된 재적재 필요. |

이 구조에서 모듈 간 import는 분리 목적에 필요한 조치입니다. 기존 전역 의존성을 전부 생성자 주입으로 변경한 것은 아닙니다. 일반 PC 환경에서 모든 모듈을 독립 실행할 수 있게 만든 것도 아닙니다. Colab Secrets, 공통 라이브러리 설치, GPU 모델 및 DB 접속이 여전히 필요합니다.

## 6. 수정하지 않은 핵심 기능

| 구간 | 확인 결과 |
|---|---|
| 기사 수집/전처리: 검색어 생성, 네이버 API, 병렬 수집, HTML 추출, 정규식, 정제 로그, 유효성 검증 | 원본 소스 이동/정의 동일 |
| 청킹/임베딩: ChunkConfig, ArticleChunker, ChunkEmbedder 및 BGE-M3 생성 | 원본 소스 이동/정의 동일 |
| 저장/불러오기: DatabaseConnectionManager, VectorStoreManager, VectorLoadManager, VectorRepository 및 기존 SQL | 원본 소스 이동/정의 동일 |
| 검색: VectorSearchManager.search(), search_db() 및 필터/스코어 처리 | 원본 소스 이동/정의 동일 |
| RAG: 프롬프트, 모델 ID/revision, vLLM 설정, 답변 생성 및 검증 | 원본 소스 이동/정의 동일 |
| UI/API: HTML 문자열, 요청·응답 구조, 판정 로직, FastAPI 라우트 및 서버 실행문 | 원본 소스 이동/정의 동일 |

## 7. 검증 방법 및 결과

1. ZIP 파일을 풀고 원본 코드 셀과 모듈의 비공백 행을 순서대로 대조했습니다. 이동 행 2,744개 모두 일치(래핑에 의한 4칸 들여쓰기 제외).
2. 원본 함수·클래스·메서드·중첩 함수 103개의 AST를 대응 파일에서 비교했습니다. 불일치 0개.
3. 이동된 원본 Python 주석 토큰 921개를 중복 포함 비교했습니다. 누락·추가 0개. 노트북에 남긴 셀은 소스 전체를 별도로 비교했습니다.
4. HTML 리터럴을 AST에서 추출하여 문자열 전체 일치 확인.
5. Python 파일 21개 모두 compile() 문법 검사 통과. ZIP 내부 파일 목록 확인 및 CRC 검사 통과.
6. 한계: 소스 비교·문법 검사입니다. 실제 모델 추론, DB 연결, 네이버·ngrok 호출, GPU에서의 서비스 동작은 이번에 재검증하지 않았습니다. 원본 주석 중 과거 CELL 번호나 실제 동작과 맞지 않는 설명도 그대로 보존했습니다.

## 부록. 모든 이동된 코드의 줄 단위 대응

비공백 행 전체를 대응시킨 표입니다. 원본 셀의 행 번호를 찾으면 정확한 모듈 위치를 확인할 수 있습니다. 연속된 행은 범위로 압축했습니다.

| 원본 실제 셀 | 원본 줄 | 결과 파일 | 결과 줄 | 들여쓰기 |
|---:|---|---|---|---|
| 2 | 1–19 | `common.py` | 1–19 | 동일 |
| 2 | 21–31 | `common.py` | 21–31 | 동일 |
| 2 | 33–34 | `common.py` | 33–34 | 동일 |
| 2 | 36–41 | `common.py` | 36–41 | 동일 |
| 2 | 43–44 | `common.py` | 43–44 | 동일 |
| 2 | 46–56 | `models.py` | 4–14 | 동일 |
| 3 | 1 | `config.py` | 3 | 동일 |
| 3 | 3–12 | `config.py` | 5–14 | 동일 |
| 3 | 14–17 | `config.py` | 16–19 | 동일 |
| 3 | 19–20 | `config.py` | 21–22 | 동일 |
| 3 | 23–25 | `config.py` | 25–27 | 동일 |
| 3 | 27 | `config.py` | 29 | 동일 |
| 3 | 30–40 | `config.py` | 32–42 | 동일 |
| 4 | 1–2 | `collector.py` | 7–8 | 동일 |
| 4 | 4–5 | `collector.py` | 10–11 | 동일 |
| 4 | 7–12 | `collector.py` | 13–18 | 동일 |
| 4 | 14–31 | `collector.py` | 20–37 | 동일 |
| 4 | 33–36 | `collector.py` | 39–42 | 동일 |
| 4 | 38–49 | `collector.py` | 44–55 | 동일 |
| 4 | 51–55 | `collector.py` | 57–61 | 동일 |
| 4 | 58–62 | `collector.py` | 64–68 | 동일 |
| 4 | 64–67 | `collector.py` | 70–73 | 동일 |
| 4 | 69–72 | `collector.py` | 75–78 | 동일 |
| 4 | 75–80 | `collector.py` | 81–86 | 동일 |
| 4 | 82–88 | `collector.py` | 88–94 | 동일 |
| 4 | 90–97 | `collector.py` | 96–103 | 동일 |
| 4 | 99–100 | `collector.py` | 105–106 | 동일 |
| 4 | 102–104 | `collector.py` | 108–110 | 동일 |
| 4 | 106–118 | `collector.py` | 112–124 | 동일 |
| 4 | 120–152 | `collector.py` | 126–158 | 동일 |
| 5 | 1–2 | `collector.py` | 160–161 | 동일 |
| 5 | 4–12 | `collector.py` | 163–171 | 동일 |
| 5 | 14–26 | `collector.py` | 173–185 | 동일 |
| 5 | 28–33 | `collector.py` | 187–192 | 동일 |
| 5 | 36 | `collector.py` | 195 | 동일 |
| 5 | 38–48 | `collector.py` | 197–207 | 동일 |
| 5 | 50–74 | `collector.py` | 209–233 | 동일 |
| 5 | 76–84 | `collector.py` | 235–243 | 동일 |
| 5 | 86–87 | `collector.py` | 245–246 | 동일 |
| 5 | 89–93 | `collector.py` | 248–252 | 동일 |
| 6 | 1–2 | `preprocessor.py` | 5–6 | 동일 |
| 6 | 4 | `preprocessor.py` | 8 | 동일 |
| 6 | 6 | `preprocessor.py` | 10 | 동일 |
| 6 | 8–12 | `preprocessor.py` | 12–16 | 동일 |
| 6 | 14–17 | `preprocessor.py` | 18–21 | 동일 |
| 6 | 19–27 | `preprocessor.py` | 23–31 | 동일 |
| 6 | 29–30 | `preprocessor.py` | 33–34 | 동일 |
| 6 | 33 | `preprocessor.py` | 37 | 동일 |
| 6 | 35–36 | `preprocessor.py` | 39–40 | 동일 |
| 6 | 38–39 | `preprocessor.py` | 42–43 | 동일 |
| 6 | 41–46 | `preprocessor.py` | 45–50 | 동일 |
| 6 | 48–58 | `preprocessor.py` | 52–62 | 동일 |
| 6 | 60–68 | `preprocessor.py` | 64–72 | 동일 |
| 6 | 70–74 | `preprocessor.py` | 74–78 | 동일 |
| 6 | 76–86 | `preprocessor.py` | 80–90 | 동일 |
| 6 | 88–95 | `preprocessor.py` | 92–99 | 동일 |
| 6 | 97–105 | `preprocessor.py` | 101–109 | 동일 |
| 6 | 107–110 | `preprocessor.py` | 111–114 | 동일 |
| 6 | 112–126 | `preprocessor.py` | 116–130 | 동일 |
| 6 | 128–134 | `preprocessor.py` | 132–138 | 동일 |
| 6 | 137–140 | `preprocessor.py` | 141–144 | 동일 |
| 6 | 142–144 | `preprocessor.py` | 146–148 | 동일 |
| 7 | 1–2 | `preprocessor.py` | 150–151 | 동일 |
| 7 | 4–5 | `preprocessor.py` | 153–154 | 동일 |
| 7 | 7–14 | `preprocessor.py` | 156–163 | 동일 |
| 8 | 1–2 | `collector.py` | 254–255 | 동일 |
| 8 | 4–13 | `collector.py` | 257–266 | 동일 |
| 8 | 15–19 | `collector.py` | 268–272 | 동일 |
| 8 | 21–56 | `collector.py` | 274–309 | 동일 |
| 8 | 58–60 | `collector.py` | 311–313 | 동일 |
| 8 | 62–72 | `collector.py` | 315–325 | 동일 |
| 8 | 74–109 | `collector.py` | 327–362 | 동일 |
| 9 | 1 | `collector.py` | 364 | 동일 |
| 9 | 3–11 | `collector.py` | 366–374 | 동일 |
| 11 | 1–5 | `connection.py` | 4–8 | 동일 |
| 11 | 7 | `connection.py` | 10 | 동일 |
| 11 | 9–16 | `connection.py` | 12–19 | 동일 |
| 11 | 18–22 | `connection.py` | 21–25 | 동일 |
| 12 | 1–6 | `connection.py` | 27–32 | 동일 |
| 12 | 8–10 | `connection.py` | 34–36 | 동일 |
| 13 | 1 | `embedder.py` | 4 | 동일 |
| 13 | 3–10 | `embedder.py` | 6–13 | 동일 |
| 14 | 1 | `chunker.py` | 4 | 동일 |
| 14 | 3–56 | `chunker.py` | 6–59 | 동일 |
| 14 | 58–68 | `chunker.py` | 61–71 | 동일 |
| 14 | 71–72 | `chunker.py` | 74–75 | 동일 |
| 14 | 74–78 | `chunker.py` | 77–81 | 동일 |
| 14 | 80–85 | `chunker.py` | 83–88 | 동일 |
| 14 | 87–91 | `chunker.py` | 90–94 | 동일 |
| 14 | 93–97 | `chunker.py` | 96–100 | 동일 |
| 14 | 99–103 | `chunker.py` | 102–106 | 동일 |
| 14 | 105–118 | `chunker.py` | 108–121 | 동일 |
| 14 | 120–134 | `chunker.py` | 123–137 | 동일 |
| 14 | 136–142 | `chunker.py` | 139–145 | 동일 |
| 14 | 144–147 | `chunker.py` | 147–150 | 동일 |
| 14 | 149–154 | `chunker.py` | 152–157 | 동일 |
| 14 | 156–165 | `chunker.py` | 159–168 | 동일 |
| 14 | 167–180 | `chunker.py` | 170–183 | 동일 |
| 14 | 182–190 | `chunker.py` | 185–193 | 동일 |
| 14 | 192–199 | `chunker.py` | 195–202 | 동일 |
| 14 | 201 | `chunker.py` | 204 | 동일 |
| 14 | 203–209 | `chunker.py` | 206–212 | 동일 |
| 14 | 211–225 | `chunker.py` | 214–228 | 동일 |
| 14 | 227–230 | `chunker.py` | 230–233 | 동일 |
| 14 | 232–236 | `chunker.py` | 235–239 | 동일 |
| 14 | 238–239 | `chunker.py` | 241–242 | 동일 |
| 14 | 241–242 | `chunker.py` | 244–245 | 동일 |
| 14 | 244 | `chunker.py` | 247 | 동일 |
| 14 | 246–257 | `chunker.py` | 249–260 | 동일 |
| 14 | 259–265 | `chunker.py` | 262–268 | 동일 |
| 14 | 267–269 | `chunker.py` | 270–272 | 동일 |
| 14 | 271–287 | `chunker.py` | 274–290 | 동일 |
| 14 | 289–290 | `chunker.py` | 292–293 | 동일 |
| 14 | 292–293 | `chunker.py` | 295–296 | 동일 |
| 14 | 295–310 | `chunker.py` | 298–313 | 동일 |
| 15 | 1–28 | `embedder.py` | 15–42 | 동일 |
| 15 | 30–31 | `embedder.py` | 44–45 | 동일 |
| 15 | 33–38 | `embedder.py` | 47–52 | 동일 |
| 15 | 40–48 | `embedder.py` | 54–62 | 동일 |
| 15 | 50–53 | `embedder.py` | 64–67 | 동일 |
| 15 | 55–57 | `embedder.py` | 69–71 | 동일 |
| 15 | 59–66 | `embedder.py` | 73–80 | 동일 |
| 15 | 68–69 | `embedder.py` | 82–83 | 동일 |
| 15 | 71–78 | `embedder.py` | 85–92 | 동일 |
| 16 | 1–20 | `store.py` | 4–23 | 동일 |
| 16 | 22–23 | `store.py` | 25–26 | 동일 |
| 16 | 25–29 | `store.py` | 28–32 | 동일 |
| 16 | 31–35 | `store.py` | 34–38 | 동일 |
| 16 | 37–45 | `store.py` | 40–48 | 동일 |
| 16 | 47–54 | `store.py` | 50–57 | 동일 |
| 16 | 56–70 | `store.py` | 59–73 | 동일 |
| 16 | 72–88 | `store.py` | 75–91 | 동일 |
| 16 | 90–95 | `store.py` | 93–98 | 동일 |
| 17 | 1–12 | `loader.py` | 5–16 | 동일 |
| 17 | 14–15 | `loader.py` | 18–19 | 동일 |
| 17 | 17–31 | `loader.py` | 21–35 | 동일 |
| 17 | 33–37 | `loader.py` | 37–41 | 동일 |
| 17 | 39–51 | `loader.py` | 43–55 | 동일 |
| 17 | 53–54 | `loader.py` | 57–58 | 동일 |
| 19 | 1–25 | `vector_search.py` | 5–29 | 동일 |
| 19 | 27–28 | `vector_search.py` | 31–32 | 동일 |
| 19 | 30–33 | `vector_search.py` | 34–37 | 동일 |
| 19 | 35–45 | `vector_search.py` | 39–49 | 동일 |
| 19 | 47–48 | `vector_search.py` | 51–52 | 동일 |
| 19 | 50–52 | `vector_search.py` | 54–56 | 동일 |
| 19 | 54–59 | `vector_search.py` | 58–63 | 동일 |
| 19 | 61–63 | `vector_search.py` | 65–67 | 동일 |
| 19 | 65–67 | `vector_search.py` | 69–71 | 동일 |
| 19 | 69–71 | `vector_search.py` | 73–75 | 동일 |
| 19 | 73–79 | `vector_search.py` | 77–83 | 동일 |
| 19 | 81–84 | `vector_search.py` | 85–88 | 동일 |
| 19 | 86–97 | `vector_search.py` | 90–101 | 동일 |
| 19 | 99–104 | `vector_search.py` | 103–108 | 동일 |
| 19 | 106–109 | `vector_search.py` | 110–113 | 동일 |
| 19 | 111–112 | `vector_search.py` | 115–116 | 동일 |
| 19 | 114–123 | `vector_search.py` | 118–127 | 동일 |
| 19 | 125–127 | `vector_search.py` | 129–131 | 동일 |
| 19 | 129 | `vector_search.py` | 133 | 동일 |
| 19 | 131–140 | `vector_search.py` | 135–144 | 동일 |
| 19 | 142–164 | `vector_search.py` | 146–168 | 동일 |
| 19 | 166–177 | `vector_search.py` | 170–181 | 동일 |
| 22 | 1–10 | `prompts.py` | 4–13 | 동일 |
| 22 | 12 | `prompts.py` | 15 | 동일 |
| 22 | 14–25 | `prompts.py` | 17–28 | 동일 |
| 22 | 27–32 | `prompts.py` | 30–35 | 동일 |
| 22 | 34–44 | `prompts.py` | 37–47 | 동일 |
| 22 | 46 | `prompts.py` | 49 | 동일 |
| 22 | 48–51 | `prompts.py` | 51–54 | 동일 |
| 22 | 53–57 | `prompts.py` | 56–60 | 동일 |
| 22 | 59–66 | `prompts.py` | 62–69 | 동일 |
| 22 | 68–73 | `prompts.py` | 71–76 | 동일 |
| 22 | 75–77 | `prompts.py` | 78–80 | 동일 |
| 22 | 79–94 | `prompts.py` | 82–97 | 동일 |
| 23 | 1–11 | `prompts.py` | 99–109 | 동일 |
| 23 | 14–26 | `prompts.py` | 112–124 | 동일 |
| 23 | 29–51 | `prompts.py` | 127–149 | 동일 |
| 23 | 54–55 | `prompts.py` | 152–153 | 동일 |
| 23 | 57–95 | `prompts.py` | 155–193 | 동일 |
| 23 | 98–99 | `prompts.py` | 196–197 | 동일 |
| 23 | 101–120 | `prompts.py` | 199–218 | 동일 |
| 23 | 122–131 | `prompts.py` | 220–229 | 동일 |
| 24 | 1–11 | `validator.py` | 4–14 | 동일 |
| 24 | 14–20 | `validator.py` | 17–23 | 동일 |
| 24 | 23–60 | `validator.py` | 26–63 | 동일 |
| 24 | 63–66 | `validator.py` | 66–69 | 동일 |
| 25 | 1–16 | `generator.py` | 6–21 | 동일 |
| 25 | 18–36 | `generator.py` | 23–41 | 동일 |
| 25 | 38–39 | `generator.py` | 43–44 | 동일 |
| 25 | 41–47 | `generator.py` | 46–52 | 동일 |
| 25 | 49–65 | `generator.py` | 54–70 | 동일 |
| 25 | 67–127 | `generator.py` | 72–132 | 동일 |
| 25 | 129–166 | `generator.py` | 134–171 | 동일 |
| 25 | 168–180 | `generator.py` | 173–185 | 동일 |
| 27 | 1 | `generator.py` | 196 | 동일 |
| 27 | 3–7 | `generator.py` | 198–202 | 동일 |
| 27 | 9 | `generator.py` | 204 | 동일 |
| 27 | 11–15 | `generator.py` | 206–210 | 동일 |
| 27 | 17–19 | `generator.py` | 215–217 | +4칸 |
| 27 | 21–23 | `generator.py` | 219–221 | +4칸 |
| 29 | 1–13 | `pipeline.py` | 7–19 | 동일 |
| 29 | 15–16 | `pipeline.py` | 21–22 | 동일 |
| 29 | 19–21 | `pipeline.py` | 25–27 | 동일 |
| 29 | 24–30 | `pipeline.py` | 30–36 | 동일 |
| 29 | 33–36 | `pipeline.py` | 39–42 | 동일 |
| 29 | 39–40 | `pipeline.py` | 45–46 | 동일 |
| 29 | 42–43 | `pipeline.py` | 48–49 | 동일 |
| 29 | 46–47 | `pipeline.py` | 52–53 | 동일 |
| 29 | 49–50 | `pipeline.py` | 55–56 | 동일 |
| 29 | 52–56 | `pipeline.py` | 58–62 | 동일 |
| 29 | 58–64 | `pipeline.py` | 64–70 | 동일 |
| 29 | 67–68 | `pipeline.py` | 73–74 | 동일 |
| 29 | 70–80 | `pipeline.py` | 76–86 | 동일 |
| 29 | 83–85 | `repository.py` | 5–7 | 동일 |
| 29 | 87–90 | `repository.py` | 9–12 | 동일 |
| 29 | 92–94 | `repository.py` | 14–16 | 동일 |
| 29 | 96–109 | `repository.py` | 18–31 | 동일 |
| 29 | 111–115 | `repository.py` | 33–37 | 동일 |
| 29 | 117–123 | `pipeline.py` | 90–96 | 동일 |
| 29 | 126–127 | `pipeline.py` | 99–100 | 동일 |
| 29 | 129–130 | `pipeline.py` | 102–103 | 동일 |
| 29 | 132–137 | `pipeline.py` | 105–110 | 동일 |
| 29 | 139–142 | `pipeline.py` | 112–115 | 동일 |
| 29 | 144–151 | `pipeline.py` | 117–124 | 동일 |
| 29 | 153–163 | `pipeline.py` | 126–136 | 동일 |
| 29 | 165–166 | `pipeline.py` | 138–139 | 동일 |
| 29 | 168–169 | `pipeline.py` | 141–142 | 동일 |
| 29 | 171–173 | `pipeline.py` | 144–146 | 동일 |
| 29 | 175–183 | `pipeline.py` | 148–156 | 동일 |
| 29 | 185–186 | `pipeline.py` | 158–159 | 동일 |
| 29 | 188–189 | `pipeline.py` | 161–162 | 동일 |
| 29 | 191–198 | `pipeline.py` | 164–171 | 동일 |
| 29 | 200–207 | `pipeline.py` | 173–180 | 동일 |
| 29 | 210–220 | `pipeline.py` | 183–193 | 동일 |
| 31 | 1–2 | `github.py` | 1–2 | 동일 |
| 31 | 4–6 | `github.py` | 4–6 | 동일 |
| 31 | 8–9 | `github.py` | 8–9 | 동일 |
| 31 | 11–18 | `github.py` | 11–18 | 동일 |
| 31 | 20 | `github.py` | 20 | 동일 |
| 31 | 22–25 | `github.py` | 22–25 | 동일 |
| 31 | 27 | `github.py` | 27 | 동일 |
| 31 | 29–30 | `github.py` | 29–30 | 동일 |
| 31 | 32–39 | `github.py` | 32–39 | 동일 |
| 32 | 1–6 | `api.py` | 12–17 | 동일 |
| 32 | 8–10 | `api.py` | 19–21 | 동일 |
| 32 | 12–27 | `ui.py` | 3–18 | 동일 |
| 32 | 29 | `ui.py` | 20 | 동일 |
| 32 | 31–36 | `ui.py` | 22–27 | 동일 |
| 32 | 38–40 | `ui.py` | 29–31 | 동일 |
| 32 | 42–47 | `ui.py` | 33–38 | 동일 |
| 32 | 49–54 | `ui.py` | 40–45 | 동일 |
| 32 | 56–62 | `ui.py` | 47–53 | 동일 |
| 32 | 64–70 | `ui.py` | 55–61 | 동일 |
| 32 | 72–73 | `ui.py` | 63–64 | 동일 |
| 32 | 75 | `ui.py` | 66 | 동일 |
| 32 | 77–82 | `ui.py` | 68–73 | 동일 |
| 32 | 84–91 | `ui.py` | 75–82 | 동일 |
| 32 | 93–102 | `ui.py` | 84–93 | 동일 |
| 32 | 104–105 | `ui.py` | 95–96 | 동일 |
| 32 | 107–110 | `ui.py` | 98–101 | 동일 |
| 32 | 112 | `ui.py` | 103 | 동일 |
| 32 | 114–118 | `ui.py` | 105–109 | 동일 |
| 32 | 120–125 | `ui.py` | 111–116 | 동일 |
| 32 | 127–128 | `ui.py` | 118–119 | 동일 |
| 32 | 130–131 | `ui.py` | 121–122 | 동일 |
| 32 | 133–141 | `ui.py` | 124–132 | 동일 |
| 32 | 143–152 | `ui.py` | 134–143 | 동일 |
| 32 | 154–159 | `ui.py` | 145–150 | 동일 |
| 32 | 161–167 | `ui.py` | 152–158 | 동일 |
| 32 | 169–174 | `ui.py` | 160–165 | 동일 |
| 32 | 176–183 | `ui.py` | 167–174 | 동일 |
| 32 | 185–210 | `ui.py` | 176–201 | 동일 |
| 32 | 212–232 | `ui.py` | 203–223 | 동일 |
| 32 | 234–248 | `ui.py` | 225–239 | 동일 |
| 32 | 250–252 | `ui.py` | 241–243 | 동일 |
| 32 | 254–256 | `ui.py` | 245–247 | 동일 |
| 32 | 258–268 | `ui.py` | 249–259 | 동일 |
| 32 | 270–276 | `ui.py` | 261–267 | 동일 |
| 32 | 278–281 | `ui.py` | 269–272 | 동일 |
| 32 | 283–289 | `ui.py` | 274–280 | 동일 |
| 32 | 291–296 | `ui.py` | 282–287 | 동일 |
| 32 | 298–307 | `ui.py` | 289–298 | 동일 |
| 32 | 309–310 | `ui.py` | 300–301 | 동일 |
| 32 | 312–317 | `ui.py` | 303–308 | 동일 |
| 32 | 319–326 | `ui.py` | 310–317 | 동일 |
| 32 | 328–330 | `ui.py` | 319–321 | 동일 |
| 32 | 332–336 | `ui.py` | 323–327 | 동일 |
| 32 | 338–341 | `ui.py` | 329–332 | 동일 |
| 32 | 343–348 | `ui.py` | 334–339 | 동일 |
| 32 | 350–351 | `ui.py` | 341–342 | 동일 |
| 32 | 353–359 | `ui.py` | 344–350 | 동일 |
| 32 | 361–364 | `ui.py` | 352–355 | 동일 |
| 32 | 366–388 | `ui.py` | 357–379 | 동일 |
| 32 | 390–412 | `ui.py` | 381–403 | 동일 |
| 32 | 414–417 | `ui.py` | 405–408 | 동일 |
| 32 | 419–420 | `ui.py` | 410–411 | 동일 |
| 32 | 422–429 | `ui.py` | 413–420 | 동일 |
| 32 | 431–447 | `ui.py` | 422–438 | 동일 |
| 32 | 449–453 | `ui.py` | 440–444 | 동일 |
| 32 | 455–458 | `ui.py` | 446–449 | 동일 |
| 32 | 460–474 | `ui.py` | 451–465 | 동일 |
| 32 | 476–479 | `ui.py` | 467–470 | 동일 |
| 32 | 481–483 | `ui.py` | 472–474 | 동일 |
| 32 | 485–494 | `ui.py` | 476–485 | 동일 |
| 32 | 496–505 | `ui.py` | 487–496 | 동일 |
| 32 | 507–526 | `ui.py` | 498–517 | 동일 |
| 32 | 528–533 | `ui.py` | 519–524 | 동일 |
| 32 | 535–542 | `ui.py` | 526–533 | 동일 |
| 32 | 544–552 | `ui.py` | 535–543 | 동일 |
| 32 | 554–571 | `ui.py` | 545–562 | 동일 |
| 32 | 573–584 | `api.py` | 24–35 | 동일 |
| 32 | 586 | `api.py` | 391 | +4칸 |
| 32 | 588–590 | `api.py` | 393–395 | +4칸 |
| 32 | 592–593 | `api.py` | 397–398 | +4칸 |
| 32 | 595–597 | `api.py` | 400–402 | +4칸 |
| 32 | 599–600 | `api.py` | 404–405 | +4칸 |
| 32 | 603–605 | `api.py` | 40–42 | 동일 |
| 32 | 608–613 | `generator.py` | 187–192 | 동일 |
| 32 | 616–619 | `api.py` | 46–49 | 동일 |
| 32 | 622–641 | `api.py` | 52–71 | 동일 |
| 32 | 643–645 | `api.py` | 406–408 | +4칸 |
| 32 | 647–648 | `api.py` | 410–411 | +4칸 |
| 32 | 650–652 | `api.py` | 413–415 | +4칸 |
| 32 | 654–658 | `api.py` | 75–79 | 동일 |
| 32 | 660–661 | `api.py` | 416–417 | +4칸 |
| 32 | 664–675 | `api.py` | 84–95 | 동일 |
| 32 | 678–684 | `api.py` | 98–104 | 동일 |
| 32 | 687–692 | `api.py` | 107–112 | 동일 |
| 32 | 694–696 | `api.py` | 114–116 | 동일 |
| 32 | 698–699 | `api.py` | 118–119 | 동일 |
| 32 | 701–704 | `api.py` | 121–124 | 동일 |
| 32 | 706–709 | `api.py` | 126–129 | 동일 |
| 32 | 711 | `api.py` | 131 | 동일 |
| 32 | 713–721 | `api.py` | 133–141 | 동일 |
| 32 | 723–731 | `api.py` | 143–151 | 동일 |
| 32 | 733 | `api.py` | 153 | 동일 |
| 32 | 735–740 | `api.py` | 155–160 | 동일 |
| 32 | 742–744 | `api.py` | 162–164 | 동일 |
| 32 | 746–750 | `api.py` | 166–170 | 동일 |
| 32 | 752–760 | `api.py` | 172–180 | 동일 |
| 32 | 762–768 | `api.py` | 182–188 | 동일 |
| 32 | 770 | `api.py` | 190 | 동일 |
| 32 | 772–773 | `api.py` | 192–193 | 동일 |
| 32 | 776–780 | `api.py` | 196–200 | 동일 |
| 32 | 782–792 | `api.py` | 202–212 | 동일 |
| 32 | 794–798 | `api.py` | 214–218 | 동일 |
| 32 | 801–804 | `api.py` | 221–224 | 동일 |
| 32 | 806–810 | `api.py` | 226–230 | 동일 |
| 32 | 812–817 | `api.py` | 232–237 | 동일 |
| 32 | 819–820 | `api.py` | 239–240 | 동일 |
| 32 | 822 | `api.py` | 242 | 동일 |
| 32 | 825–838 | `api.py` | 245–258 | 동일 |
| 32 | 841–856 | `api.py` | 261–276 | 동일 |
| 32 | 859–862 | `api.py` | 279–282 | 동일 |
| 32 | 864–867 | `api.py` | 284–287 | 동일 |
| 32 | 869–877 | `api.py` | 289–297 | 동일 |
| 32 | 879–881 | `api.py` | 299–301 | 동일 |
| 32 | 883–895 | `api.py` | 303–315 | 동일 |
| 32 | 897–916 | `api.py` | 317–336 | 동일 |
| 32 | 919–920 | `api.py` | 339–340 | 동일 |
| 32 | 922–925 | `api.py` | 342–345 | 동일 |
| 32 | 928–932 | `api.py` | 348–352 | 동일 |
| 32 | 935–950 | `api.py` | 355–370 | 동일 |
| 32 | 953–959 | `api.py` | 373–379 | 동일 |
| 32 | 962–965 | `api.py` | 382–385 | 동일 |
| 32 | 968–973 | `main.py` | 11–16 | +4칸 |
| 32 | 975–977 | `main.py` | 18–20 | +4칸 |
| 32 | 979–982 | `main.py` | 22–25 | +4칸 |
| 32 | 984 | `main.py` | 27 | +4칸 |
| 32 | 986–990 | `main.py` | 29–33 | +4칸 |
| 32 | 992–1004 | `main.py` | 35–47 | +4칸 |

