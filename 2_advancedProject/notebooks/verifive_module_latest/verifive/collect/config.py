# CELL 3. 요청 헤더·네이버 수집 설정 (본문 선택자, 검색 API 주소, 관련 기사 수집 파라미터)

# ┌─ 처리 흐름 로드맵 (질문 한 건 → 근거 기사 Article 목록) ──────────────────────────────┐
# │ CELL 8 collect_articles(question)  ← 진입점                                        │
# │   └─ CELL 7  collect_naver_related_articles : 아래 순서로 전체를 조립                │
# │        ├─ CELL 3  build_search_plan (_llm_build_queries) : 질문 → LLM 검색어·키워드  │
# │        ├─ CELL 3  _related_search_api : 검색어 → 네이버 뉴스 API 호출 → 후보 URL     │
# │        ├─ CELL 4  extract_from_url : 후보 URL → HTML 수집 → Article 메타데이터 추출  │
# │        │    └─ CELL 5  _apply_cleaning (clean_news_body) : 본문 노이즈·개인정보 정제 │
# │        └─ CELL 6  validate_record_object : 정제 결과 필수값 검증 → 최종 채택 심사    │
# │   결과 dict(related_articles)                                                      │
# └────────────────────────────────────────────────────────────────────────────────────┘

# 봇 차단을 피하기 위해 일반 브라우저처럼 보이도록 User-Agent를 지정한 요청 헤더
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
}

# 네이버 기사 본문이 들어 있는 영역의 CSS 선택자
NAVER_BODY_SELECTOR = "#dic_area"


# 관련 기사 검색에 쓰는 NAVER API HUB 뉴스 검색 API 주소.
# 인증정보는 코드에 적지 않고 Drive의 .env에 넣어 두며, 검색할 때 읽어 사용한다.
#   NAVER_CLIENT_ID: Client ID / NAVER_CLIENT_SECRET: Client Secret

NAVER_RELATED_API_URL = "https://naverapihub.apigw.ntruss.com/search/v1/news"


# 관련 기사 검색·수집 설정 (질문 한 건 기준)
RELATED_NEWS_CONFIG = {
    "max_keywords": 6,               # 질문 한 건에서 검색에 쓸 키워드의 최대 개수 (포함 관계 표현을 제거한 뒤 적용)
    "max_queries": 3,                # 질문 한 건당 만들 검색어(키워드 조합)의 최대 개수
    "results_per_query": 7,          # 검색어 한 개당 받아 올 API 검색 결과 수(1~100)
    "max_articles_per_question": 3,  # 질문 한 건당 채택할 관련 기사 수 (이미 저장된 기사를 재사용한 건수 포함)
    "max_fetch_per_question": 6,     # 질문 한 건당 새로 본문을 수집해 볼 기사 수의 상한
    "timeout": 10,                   # 검색 API 요청 제한 시간(초)
    "attempts": 3,                   # 검색 API 호출 최대 시도 횟수 (연결 실패·시간 초과·429·5xx일 때 재시도, 첫 시도 포함)
    "request_interval": 0.1,         # 검색 API 호출 직전에 두는 대기 시간(초)
}

KOREA_BODY_SELECTOR = "div.article_body"      # 브리핑 본문 영역
KOREA_HEADER_SELECTOR = "div.article_wrap"    # 작성일·발표자가 들어 있는 영역
KOREA_SITEMAP_URL = "https://www.korea.kr/sitemap_briefing.xml"
KOREA_URL_KEYWORD = "policyBriefingView"      # 이 주소만 사용 (presidentView 등은 제외)
KOREA_REQUEST_INTERVAL = 1.0                  # 사이트 부담을 줄이기 위한 요청 간 대기(초)
KOREA_MIN_BODY_CHARS = 200                    # 정제 후 본문이 이보다 짧으면 제외
