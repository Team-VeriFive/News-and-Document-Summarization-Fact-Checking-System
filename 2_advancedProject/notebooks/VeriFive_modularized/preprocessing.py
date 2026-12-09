from __future__ import annotations
import hashlib, html as htmlmod, re, requests, time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Optional, Any
from unicodedata import normalize
from urllib.parse import urlparse, parse_qs
from bs4 import BeautifulSoup
from google.colab import userdata


# 기사 한 건을 담는 공통 데이터 형식 (수집 → 정제 → 검증 단계가 같은 객체를 주고받음)
@dataclass
class Article:
    url: Optional[str] = None                     # 기사 주소(네이버 기사 URL)
    title: Optional[str] = None                   # 기사 제목
    raw_body: str = ""                            # 정제 전 본문
    body: str = ""                                # 정제 후 본문
    published_at: Optional[str] = None            # 발행 일시
    press: Optional[str] = None                   # 언론사명
    clean_log: list = field(default_factory=list) # 정제 로그
    warnings: list = field(default_factory=list)  # 경고 목록

# CELL 2. 요청 헤더·네이버 수집 설정 (본문 선택자, 검색 API 주소, 관련 기사 수집 파라미터)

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
# 인증정보는 코드에 적지 않고 Colab 보안 비밀에 등록해 두며, 검색할 때 읽어 사용한다.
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

# CELL 3. 검색 계획 수립(build_search_plan)과 네이버 관련 기사 검색 유틸
# 처리 흐름 ②-1: LLM 검색어 생성 → 네이버 뉴스 검색 API 호출 → 후보 URL

_QUERY_GEN_SYSTEM_PROMPT = """당신은 한국어 뉴스 검색어 추출기입니다.
사용자의 질문이나 주장을 검증하기 위해 네이버 뉴스 API에서 관련 기사를 찾기 위한 검색어 3개를 만드세요.

규칙:
1. 반드시 사용자 입력에 포함된 핵심 명사, 고유명사, 수치만 조합해 검색어를 만드세요. 입력에 없는 새로운 개념, 상위어, 배경 단어를 임의로 만들어내지 마세요.
2. 모든 검색어에는 질문의 핵심 주체(인물, 기업, 기관, 대상)가 반드시 포함되어야 합니다.
3. 각 검색어는 2~3개의 단어를 공백으로 구분해 작성하세요. (조사, 어미, 문장 형태 금지)
4. 3개의 검색어는 입력 내 핵심 단어들의 조합을 조금씩 달리해 구성하되, 본래 의도를 벗어나지 마세요.
5. 한 줄에 검색어 하나씩, 번호나 글머리표(-, *) 없이 순수 검색어만 3줄 출력하세요."""

# 사용자의 질문을 LLM에 전달해 뉴스 검색용 검색어 목록을 생성.
def _llm_build_queries(question_text, max_queries, generator):
    # question_text : 질문, max_queries : SELL 2 RELATED_NEWS_CONFIG, generator : LLM
    try:
        raw, _ = generator._generate([
            {"role": "system", "content": _QUERY_GEN_SYSTEM_PROMPT},
            {"role": "user", "content": question_text},
        ])
        queries = []
        for line in raw.splitlines():
            q = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", line).strip().strip("\"'`")
            q = " ".join(q.split())
            if q and len(q) <= 60:
                queries.append(q)
        return list(dict.fromkeys(queries))[:max_queries] or [question_text]
    except Exception as e:
        print(f"[오류] LLM 검색어 생성 실패: {e}") # 에러 원인 출력
        return [question_text]         # 실패 시 원문으로라도 검색

# LLM으로 질문에서 뉴스 검색어를 생성하고, 그 검색어 속 단어들을 후보 채점용 키워드로 추출
def build_search_plan(question_text, config, generator):
    # question_text : 질문, config : CELL 2의 RELATED_NEWS_CONFIG, generator : LLM
    queries = _llm_build_queries(question_text, config["max_queries"], generator)

    # LLM이 만든 검색어에서 공백 단위로 개별 단어를 뽑아 후보 기사 제목·요약 채점(matched_keywords)에 사용
    selected_keywords, kept_keys = [], []
    for q in queries:
        for word in q.split():
            key = _related_normalize_text(word)
            if len(key) >= 2 and key not in kept_keys:
                kept_keys.append(key)
                selected_keywords.append(word)
            if len(selected_keywords) >= config["max_keywords"]:
                break
        if len(selected_keywords) >= config["max_keywords"]:
            break

    return {
        "question_text": question_text,
        "keywords": selected_keywords,
        "queries": queries,
    }


# ──────────────── 네이버 관련 기사 검색 유틸 ────────────────
class _RelatedNewsAPIError(RuntimeError):
    def __init__(self, message, fatal=False):
        super().__init__(message)
        self.fatal = fatal

# 중복 제거 및 매칭용 표기 통일
def _related_normalize_text(value): # value : 검색 키워드 ,기사제목 요약
    return " ".join(normalize("NFKC", value).casefold().split())
# 없으면 AI와 ａｉ, OpenAI와 openai를 다른 키워드 취급하여 키워드 중복이 발생할 수도 있다.

# 제목에서 강조 태그 <b> 제거
def _related_search_text(value): # value : 기사 제목
    value = str(value or "").replace("<b>", "").replace("</b>", "")
    return " ".join(htmlmod.unescape(value).split())


# 네이버 뉴스/연예/스포츠 기사 URL을 https://naver.com{oid}/{aid} 형태로 통일
def _related_naver_url(value): # value : 기사 웹 주소 URL
    try:
        parsed = urlparse(str(value or "").strip())
        if parsed.scheme not in ("http", "https") or parsed.username or parsed.password:
            return None

        allowed_hosts = (
            "n.news.naver.com", "news.naver.com",
            "m.entertain.naver.com", "entertain.naver.com",
            "m.sports.naver.com", "sports.naver.com",
        )
        if parsed.hostname not in allowed_hosts:
            return None

        m = re.search(r"/(?:mnews/)?article/(\d+)/(\d+)", parsed.path)
        if m:
            oid, aid = m.group(1), m.group(2)
        elif "read.naver" in parsed.path:
            query = parse_qs(parsed.query)
            oid, aid = query.get("oid", [""]), query.get("aid", [""])
        else:
            return None

        if not (oid.isascii() and aid.isascii() and oid.isdigit() and aid.isdigit()):
            return None

        return "https://" + "n.news." + "naver.com" + f"/article/{oid}/{aid}"
    except ValueError:
        return None

# Colab 보안 비밀에 등록된 NAVER API HUB 인증정보를 읽어 요청 헤더로 만든다.
def _related_api_headers():
    try:
        client_id = userdata.get("NAVER_CLIENT_ID")
        client_secret = userdata.get("NAVER_CLIENT_SECRET")
    except Exception:
        raise RuntimeError(
            "Colab 보안 비밀에 NAVER API HUB의 NAVER_CLIENT_ID와 "
            "NAVER_CLIENT_SECRET을 등록하고 노트북 액세스를 허용하세요."
        ) from None
    if not client_id or not client_secret:
        raise ValueError("네이버 API 인증정보가 비어 있습니다.")
    return {"X-NCP-APIGW-API-KEY-ID": client_id, "X-NCP-APIGW-API-KEY": client_secret}

# 검색어 하나로 네이버 뉴스 검색 API를 호출해 결과 항목(items) 목록을 반환
def _related_search_api(query, headers, config):
    # query : 뉴스 검색어, headers : API 헤더, config : SELL 2의 RELATED_NEWS_CONFIG
    params = {"query": query, "display": config["results_per_query"],
              "start": 1, "sort": "sim", "format": "json"}
    reason = "검색 API 요청 실패"
    for attempt in range(config["attempts"]):
        time.sleep(config["request_interval"])
        try:
            response = requests.get(NAVER_RELATED_API_URL, headers=headers, params=params,
                                    timeout=config["timeout"], allow_redirects=False)
        except (requests.Timeout, requests.ConnectionError):
            reason = "검색 API 연결 실패 또는 시간 초과"
        else:
            status = response.status_code
            if status == 200:
                try:
                    data = response.json()
                except ValueError:
                    raise _RelatedNewsAPIError("검색 API 응답이 올바른 JSON이 아닙니다.") from None
                if not isinstance(data, dict) or not isinstance(data.get("items"), list):
                    raise _RelatedNewsAPIError("검색 API 응답에 items 목록이 없습니다.")
                return data["items"]
            if status in (401, 403):
                raise _RelatedNewsAPIError(
                    f"네이버 API 인증 또는 권한 오류(HTTP {status}). "
                    "NAVER API HUB용 키와 뉴스 API 이용 설정을 확인하세요.", fatal=True)
            reason = f"검색 API HTTP {status}"
            if status != 429 and not 500 <= status < 600:
                raise _RelatedNewsAPIError(reason, fatal=True)
        if attempt + 1 < config["attempts"]:
            time.sleep(2 ** attempt)
    raise _RelatedNewsAPIError(f"{reason}: {config['attempts']}회 시도 후 중단")

# CELL 4. HTML 수집·메타데이터 추출 유틸, 네이버 기사 URL → Article 추출 (extract_from_url)
# 처리 흐름 ②-2: 후보 URL → HTML 수집 → Article (본문 정제는 CELL 6 호출)

# 네이버 기사 페이지에서 언론사명 추출 (찾지 못하면 None)
def _naver_press(soup):
    # 로고 이미지가 있으면 그 alt 값을 우선 사용
    logo = soup.select_one(".media_end_head_top_logo img[alt]")
    if logo and logo.get("alt", "").strip(): return logo["alt"].strip()
    # 이미지 대신 텍스트 로고를 쓰는 언론사
    text_logo = soup.select_one(".media_end_head_top_logo_text")
    if text_logo and text_logo.get_text(" ", strip=True): return text_logo.get_text(" ", strip=True)
    return None

# URL의 HTML을 받아 문자열로 반환한다.
# HTTP 오류 응답(4xx·5xx)은 재시도 없이 바로 예외가 된다.
def _fetch_html(url, timeout=5, attempts=2):
    for attempt in range(attempts):
        try:
            r = requests.get(url, headers=HEADERS, timeout=timeout)
            r.raise_for_status()
            # 인코딩 정보가 없거나 기본값(ISO-8859-1)이면 본문에서 추정한 인코딩으로 바꿔 한글 깨짐을 막는다.
            if r.encoding is None or r.encoding.lower() == "iso-8859-1": r.encoding = r.apparent_encoding
            return r.text
        except (requests.Timeout, requests.ConnectionError):
            if attempt + 1 >= attempts: raise
            time.sleep(1)

# <meta> 태그에서 content 값을 찾아 반환한다. 이름을 앞에서부터 시도하며, property 또는 name 속성이 일치하는 첫 값을 사용 (예: og:title).
# 찾지 못하면 None
def _meta(soup, *names):
    for n in names:
        tag = soup.find("meta", attrs={"property": n}) or soup.find("meta", attrs={"name": n})
        if tag and tag.get("content"): return tag["content"].strip()


# 네이버 기사 URL → Article 추출 (extract_from_url)

def extract_from_url(url: str) -> Article:
    """네이버 기사 URL 한 건을 받아 Article(제목·언론사·발행일·정제 본문)을 만든다.
    페이지 가져오기 실패나 본문 영역 없음은 예외를 던지지 않고 art.warnings에 사유를 남긴 채 반환한다. (이때 body는 비어 있음)"""
    art = Article(url=url)
    # 페이지 가져오기: 연결 실패·시간 초과는 _fetch_html이 재시도하고, 끝내 실패하면 경고로 기록
    try:
        page = _fetch_html(url)
    except Exception as e:
        art.warnings.append(f"페이지 가져오기 실패: {e}")
        return art
    soup = BeautifulSoup(page, "lxml")    # lxml 파서로 HTML 파싱

    # 본문 영역(#dic_area)을 찾아 불필요한 요소를 제거한 뒤 텍스트만 추출
    node = soup.select_one(NAVER_BODY_SELECTOR)
    if node:
        for related in node.find_all("div", recursive=False):
            if related.find("figure") and re.search(r"https?://", related.get_text(" ", strip=True)):
                related.decompose() # 본문 뒤에 붙은 관련 기사 카드(사진과 링크 주소가 있는 div) 제거
        # 사진과 설명을 함께 감싼 span까지 제거해야 바깥 em 캡션이 남지 않는다.
        for photo in list(node.select(".end_photo_org")):
            wrapper = photo.parent
            if wrapper and wrapper.name == "span" and wrapper.find("em", recursive=False):
                wrapper.decompose()
            else:
                photo.decompose()
        # 남은 스크립트·스타일·사진 설명(.img_desc)·figure 제거
        for junk in node.select("script, style, .img_desc, figure"):
            junk.decompose()
        # b·i·span 등 인라인 서식 태그는 문단 구분이 아니므로 풀고 인접 문자열을 합친다.
        for inline in list(node.find_all(["b", "strong", "i", "u", "em", "span"])):
            inline.unwrap()
        node.smooth()    # 태그를 풀면서 쪼개진 문자열 조각을 하나로 합침
        body = node.get_text("\n", strip=True)    # 남은 텍스트 조각을 줄바꿈으로 이어 붙여 본문 추출
    else:
        # 본문 영역이 없으면(페이지 구조 변경·미지원 화면) 경고만 남기고 종료
        art.warnings.append("본문 영역을 찾지 못했습니다: 네이버 페이지 구조 변경 또는 지원하지 않는 화면일 수 있습니다.")
        return art

    # 제목: og:title → twitter:title → <title> 순으로 사용
    title = _meta(soup, "og:title", "twitter:title") or (soup.title.string if soup.title else None)
    # 언론사와 발행일 추출 (발행일은 data-date-time 속성 값)
    art.press = _naver_press(soup)
    date_tag = soup.select_one(".media_end_head_info_datestamp_time")
    published_raw = date_tag.get("data-date-time") if date_tag else None
    # 값이 없거나 공백뿐이면 None
    art.published_at = str(published_raw).strip() or None if published_raw else None
    art.title = title

    # 본문 정제 (정제 전 원문은 raw_body에 보존)
    _apply_cleaning(art, body)

    # 발행일 언론사 값이 비어 있으면(False) 경고 추가.
    for ok, msg in [(art.published_at, "발행일 추출 실패: 수동 입력 필요 (상대 시점 해석 불가)"), (art.press, "언론사 추출 실패")]:
        if not ok:
            art.warnings.append(msg)
    return art

# CELL 5. 데이터 정제 규칙·본문 정제 함수
# 처리 흐름 ②-3: Article 본문 정제 (정제 결과 검증은 CELL 7)

# ──────────────── 데이터 정제 규칙 (개인정보·노이즈 문구를 찾는 정규식 모음) ────────────────

# 해야할 일: 네이버 기사를 계속 투입해 보고, 한 번도 걸리지 않은 정제 규칙은 삭제할지 검토

# ── 개인정보 패턴 ──
PHONE_PATTERN = r"(?<!\d)(?:01[016789]-?\d{3,4}-?\d{4}|0\d{1,2}-?\d{3,4}-?\d{4})(?!\d)"
RRN_PATTERN = r"(?<!\d)\d{6}-?[1-4]\d{6}(?!\d)"
EMAIL_PATTERN = r"[\w.%+-]+@[\w-]+(?:\.[\w-]+)+"
PII_PATTERNS = [("이메일 주소 삭제", EMAIL_PATTERN), ("전화번호 삭제", PHONE_PATTERN), ("주민등록번호 삭제", RRN_PATTERN)]

# 문장 중간에 섞여 있는 노이즈
INLINE_NOISE = [
    ("인라인 사진 표지 삭제", r"<\s*(?:사진|영상|이미지)\s*>|\(\s*사진\s*\)|[·,]\s*사진(?=\))")
]

# 중복되던 사진 출처·연락처·제보 안내 정규식을 6개의 핵심 패턴으로 통폐합
NOISE_LINE = [
    ("안내·링크 전용 줄", r"^\s*[▶▷☞►■※]?\s*(?:[가-힣A-Za-z ]{0,12}[:：]\s*)?(?:https?://|www\.)\S+\s*$"),
    ("사진·자료 출처 줄", r"^\s*[\[【(（]?\s*(?:사진|영상|그래픽|자료|이미지)(?:\s+(?:출처|제공))?\s*[=:：][^\]】)）\n]{1,40}[\]】)）]?\s*$"),
    ("구독·제보 안내 줄", r"^\s*[▶▷☞►■※]?\s*(?:[^.\n]{0,40}구독해\s*주세요!?|[^.\n]{0,20}제보[^.\n]{0,60}(?:기다립니다|받습니다|됩니다|시작입니다)[.!]?)\s*$"),
    ("연락처 라벨 줄", r"^\s*[▶▷☞►■※]?\s*[\[【(]?\s*(?:이메일|e-?mail|메일|전화|카카오톡|카톡|홈페이지|연락처|제보)\s*[\]】)]?\s*[:：]?\s*$"),
    ("기사 끝 표시", r"^\W*끝\W*$"),
    ("자살예방 안내 문구", r"^\s*※[^\n]*(?:자살예방\s*상담전화|마들랜|129\.go\.kr)"),
]

# 제어 문자(탭·줄바꿈 LF/CR은 제외)
INVISIBLE = re.compile(r"[\u200b-\u200f\u2028\u2029\u202a-\u202e\u2060\ufeff\x00-\x08\x0b\x0c\x0e-\x1f]")


# ──────────────── 데이터 정제 함수 (본문 정제) ────────────────

# 광고·구독·채널 추가 안내 줄을 찾아 삭제하는 키워드 (줄을 소문자로 바꿔 비교하므로 소문자로 작성)
BOILERPLATE_MARKERS = ("광고 문구", "광고 보기", "[광고]", "(광고)", "구독 신청", "구독하기", "구독 안내", "무단전재", "copyright", "채널 추가", "친구 추가")

# 약어(Mr.·Dr.·U.S.·Inc. 등), 대문자 한 글자 약어(A.), 줄 시작이나 공백 뒤의 1~2자리 번호(1., 12.) 뒤에서는 자르지 않는다. (!·?는 기준이 아님)
SENT_SPLIT = re.compile(r"(?<!Mr\.)(?<!Mrs\.)(?<!Ms\.)(?<!Dr\.)(?<!Prof\.)(?<!U\.S\.)(?<![A-Z]\.)(?<!Inc\.)(?<!Co\.)(?<!Ltd\.)(?<!Corp\.)(?<!No\.)(?<!St\.)(?<!vs\.)(?<!^\d\.)(?<!^\d\d\.)(?<!\s\d\.)(?<!\s\d\d\.)(?<=\.)\s+")

# 기사 첫머리의 머리말 패턴 2종 (동적 생성 대신 범용 패턴으로 단순화)
# ① (지역=언론사) 또는 [언론사] + 선택적 기자 바이라인  ② (매체명) OOO 기자 =
HEAD_PATTERNS = [
    ("언론사·지역 머리말", r"^\s*[(\[【<][^)\]\】>\n]{1,30}[)\]】>]\s*(?:[가-힣]{2,5}(?:[\s,·]+[가-힣]{2,5}){0,2}\s*(?:인턴\s+)?(?:기자|특파원)\s*[=:|ㅣ·/\-]?\s*)?"),
    ("기자 바이라인", r"^\s*(?:[가-힣A-Za-z0-9]{1,15}\s+)?[가-힣]{2,5}(?:[\s,·]+[가-힣]{2,5}){0,2}\s*(?:인턴\s+)?(?:기자|특파원)\s*[=:|ㅣ·/\-]\s*"),
]

def clean_news_body(text: str, meta: dict) -> tuple[str, list[dict]]:
    """구조 기반 정제. 처리 순서: 문자 정리 → 문장 속 노이즈·개인정보 삭제 → 짧은 노이즈·광고·구독 줄 삭제
    → 문장 분리 → 기사 머리말 삭제 → 중복 문장 삭제.
    meta(title/press)에 이미 있는 정보(제목 반복, 언론사 머리말)는 본문에서 제거한다.
    반환: (정제된 본문, 정제 로그 목록[{type, detail, value}])"""
    title = meta.get("title")
    log = []    # 정제 로그: 삭제·변경한 내용을 규칙별로 기록
    # 대상 항목(items)이 있을 때만 로그에 한 줄 추가. 여러 건이면 detail 뒤에 건수를 붙임
    def note(kind, detail, items):
        if items:
            log.append({"type": kind, "detail": detail if len(items) == 1 else f"{detail} ({len(items)}건)", "value": str(items)})

    # 1) 문자 정리: HTML 엔티티 해제 → 전각 문장부호(．！？)·′″‥를 일반 문자로 통일 → 보이지 않는 문자 삭제
    #    → 탭·특수 공백(nbsp·전각 공백)을 일반 공백 한 칸으로
    t = htmlmod.unescape(text)
    punctuation = re.findall(r"[．！？′″‥]", t)
    note("불필요한 문자 정제", "전각·인용 문장 부호를 표준 형태로 통일", punctuation)
    t = t.translate(str.maketrans({"．": ".", "！": "!", "？": "?", "′": "'", "″": '"', "‥": ".."}))
    junk = INVISIBLE.findall(t)
    note("불필요한 문자 정제", "보이지 않는 제어/깨짐 문자 삭제", [f"{len(junk)}자"] if junk else [])
    t = re.sub(r"[ \t\xa0\u3000]+", " ", INVISIBLE.sub("", t))

    # 2) 문장 속 노이즈(인라인 사진 표지 등)와 개인정보(이메일·전화번호·주민등록번호) 삭제. 삭제한 값은 로그에 기록
    for kind, rules in (("노이즈 정제", INLINE_NOISE), ("개인정보 정제", PII_PATTERNS)):
        for detail, pat in rules:
            note(kind, detail, [m.group(0) for m in re.finditer(pat, t)])
            t = re.sub(pat, "", t)

    # 3) 줄(문단) 단위로, 150자 이하이면서 NOISE_LINE 규칙에 걸리거나 100자 이하이면서 BOILERPLATE_MARKERS가 든 줄을 삭제하고 빈 줄도 함께 제거
    paras, dropped = [], {}
    for p in (x.strip() for x in t.split("\n")):
        hit = next((n for n, pat in NOISE_LINE if p and len(p) <= 150 and re.search(pat, p)), None)
        if not hit and is_boilerplate(p): hit = "광고·구독 문구"
        if hit:
            dropped.setdefault(hit, []).append(p)
        elif p:
            paras.append(p)
    for n, items in dropped.items():
        note("노이즈 정제", f"{n} 삭제", items)

    # 4) 머리말·중복 판정을 위해 문단을 문장으로 나누되, 각 문장이 속한 원문 문단 번호를 함께 보관한다. (뒤에서 문단 경계를 복원하기 위함)
    #    (문장 단위로 NOISE_LINE을 다시 적용하지 않는다: 문단 중간의 본문 문장 오삭제 방지)
    lines, line_paragraphs = [], []
    for paragraph_index, paragraph in enumerate(paras):
        for sentence in (x.strip() for x in SENT_SPLIT.split(paragraph)):
            if sentence:
                lines.append(sentence)
                line_paragraphs.append(paragraph_index)

    # 5) 기사 머리말 삭제: 처음 10개 문장 안에서 (지역=언론사)·[언론사]·'OOO 기자 =' 등 머리말 패턴을 패턴별로 1회만 지운다.
    done = set()
    for i in range(min(10, len(lines))):
        for name, pat in HEAD_PATTERNS:
            m = re.match(pat, lines[i])
            if m and name not in done:
                done.add(name)
                note("노이즈 정제", f"기사 {name} 삭제", [m.group(0)])
                lines[i] = lines[i][m.end():].strip()

    # 머리말을 지운 뒤 빈 문장이 된 항목을 문단 번호 목록과 함께 제거
    pairs = [(line, pi) for line, pi in zip(lines, line_paragraphs) if line]
    lines = [line for line, _ in pairs]
    line_paragraphs = [pi for _, pi in pairs]

    # 6) 중복 문장 삭제: 제목과 같은 문장, 그리고 앞에서 이미 나온 20자 이상 문장(공백 무시 비교)을 삭제한다.
    #    이어서 같은 문단의 문장은 공백으로, 문단이 바뀌면 줄바꿈 1번으로 이어 붙인다.
    title_key = re.sub(r"\s+", "", title) if title else ""
    seen = {title_key} if title_key else set()
    out, out_paragraphs, dups = [], [], []
    for line, paragraph_index in zip(lines, line_paragraphs):
        key = re.sub(r"\s+", "", line)
        if key in seen and (len(key) >= 20 or key == title_key):
            dups.append(line)
            continue
        out.append(line)
        out_paragraphs.append(paragraph_index)
        if len(key) >= 20:
            seen.add(key)
    note("중복 정제", "반복 문장/제목 중복 삭제", dups)

    cleaned_parts = []
    for index, line in enumerate(out):
        if index:
            cleaned_parts.append("\n" if out_paragraphs[index] != out_paragraphs[index - 1] else " ")
        cleaned_parts.append(line)
    body = "".join(cleaned_parts).strip()
    return body, log


def _apply_cleaning(art: Article, raw: str):
    """정제 전 본문을 raw_body에 보존하고, 정제 결과(body)와 정제 로그(clean_log)를 Article에 기록한다."""
    art.raw_body = raw
    art.body, art.clean_log = clean_news_body(raw, {'title': art.title, 'press': art.press})

# 문단 단위 광고·구독 문구 탐지: 100자 이하이고 BOILERPLATE_MARKERS 중 하나가 들어 있으면 True
def is_boilerplate(p: str) -> bool:
    return len(p) <= 100 and any(marker in p.lower() for marker in BOILERPLATE_MARKERS)

# CELL 6. 정제 결과 검증 (데이터 정제·검증 함수 중 검증 부분)
# 처리 흐름 ②-4: 정제 결과 검증 → 채택 심사 (CELL 8에서 validate_record_object 호출)

# 비어 있으면 검증 오류로 처리하는 필수 필드
REQUIRED_TEXT_FIELDS = ("title", "body")

def validate_record_object(art: Article) -> dict[str, Any]:
    """기사 1건의 필수 정보를 검증해 {"errors": [...]} 를 반환한다.
    - errors: 필수 필드 누락"""
    errors = []
    missing = [field for field in REQUIRED_TEXT_FIELDS if not (getattr(art, field) or "").strip()]
    if missing:
        errors.append("필수 값 누락: " + ", ".join(missing))
    return {"errors": errors}

# CELL 7. 검색 계획 수립과 네이버 관련 기사 수집
#   키워드 정리·검색어 조합(build_search_plan, CELL 4에 정의) → 네이버 검색 → 본문 수집·검증 → 근거 기사 채택(collect_naver_related_articles)

def collect_naver_related_articles(question_text, config, known_urls, generator):
    """질문 한 건에 대해 네이버 뉴스를 검색해 근거로 쓸 관련 기사를 수집하고, 이력과 함께 dict로 반환한다.
    known_urls: 이미 저장된 기사 URL. 본문을 다시 받지 않고 재사용으로 처리한다.
    generator: RAGGenerator 인스턴스. LLM으로 검색어를 생성한다.
    반환 키: question(검색 계획), related_articles(새로 수집한 Article), reused_urls(재사용한 URL),
            search_log(검색 이력), collection_log(후보 제외·본문 수집 이력)"""
    plan = build_search_plan(question_text, config, generator=generator)
    # 반환용 결과 틀
    result = {"question": plan, "related_articles": [], "reused_urls": [],
            "search_log": [], "collection_log": []}

    headers = _related_api_headers()    # 인증정보 읽기 (없으면 여기서 오류)
    known_urls = set(known_urls)  # 이미 저장된 기사 URL
    seen_body_digests = set()          # 정제 본문이 같은 기사가 근거로 중복 채택되는 것을 막는 용도
    selected = result["related_articles"]    # 이번에 새로 채택한 기사 목록 (결과 dict의 같은 리스트)
    candidates = {}    # {정규화한 기사 URL: 후보 정보} — 여러 검색어에서 나온 같은 기사는 하나로 합침

    # 1) 검색어마다 검색 API를 호출해 네이버 뉴스 URL 후보를 모은다.
    for query in plan["queries"]:
        # 치명적 오류(인증 등)는 전체 중단, 그 외 실패는 이력에 기록하고 다음 검색어로 넘어감
        try:
            hits = _related_search_api(query, headers, config)
        except _RelatedNewsAPIError as exc:
            if exc.fatal:
                raise
            result["search_log"].append({"query": query,
                "status": "검색 실패", "count": 0, "reason": str(exc)})
            continue
        result["search_log"].append({"query": query,
            "status": "검색 완료", "count": len(hits), "reason": ""})
        for rank, hit in enumerate(hits, start=1):
            # originallink는 출처 정보로만 보관하며 본문 수집에는 사용하지 않습니다.
            url = _related_naver_url(hit.get("link"))
            # 지원하지 않는 주소(네이버 뉴스가 아닌 링크 등)는 후보에서 제외하고 이력에 남김
            if not url:
                result["collection_log"].append({
                    "url": hit.get("link") or "", "status": "후보 제외",
                    "reason": "지원하는 네이버 뉴스 기사 URL이 아닙니다."})
                continue
            title = _related_search_text(hit.get("title"))
            description = _related_search_text(hit.get("description"))
            searchable = _related_normalize_text(title + " " + description)
            # 검색 결과의 제목·요약에 실제로 들어 있는 키워드 (후보 정렬에 사용)
            matched = [term for term in plan["keywords"]
            if _related_normalize_text(term) in searchable]
            # 처음 나온 URL이면 후보로 등록하고, 이미 있으면 기존 후보에 순위·검색어·일치 키워드를 합침
            candidate = candidates.setdefault(url, {"url": url, "title": title,
                "queries": [],
                "matched_keywords": [], "best_rank": rank})
            candidate["best_rank"] = min(candidate["best_rank"], rank)
            if query not in candidate["queries"]:
                candidate["queries"].append(query)
            candidate["matched_keywords"] = list(dict.fromkeys(candidate["matched_keywords"] + matched))

    # 2) 후보 정렬: 일치 키워드가 많은 순 → 검색 순위가 높은 순 → 여러 검색어에 걸린 순
    ranked = sorted(candidates.values(), key=lambda candidate: (
        -len(candidate["matched_keywords"]), candidate["best_rank"], -len(candidate["queries"])))

    # 3) 본문 선수집: 상위 후보 중 아직 저장되지 않은 URL의 본문을 병렬로 미리 받아 둔다.
    def _prefetch(u):
        try:
            return extract_from_url(u)
        except Exception as e:
            return Article(url=u, warnings=[f"본문 수집 오류: {type(e).__name__}"])
    # 선수집 대상: 아직 저장되지 않은 상위 후보 최대 max_fetch_per_question건
    to_fetch = [c["url"] for c in ranked
                if c["url"] not in known_urls][:config["max_fetch_per_question"]]
    with ThreadPoolExecutor(max(1, len(to_fetch))) as pool:
        prefetched = dict(zip(to_fetch, pool.map(_prefetch, to_fetch)))

    # 4) 후보를 순서대로 훑으며 재사용·신규 채택 여부를 결정한다. (채택 수가 max_articles_per_question에 도달하면 중단)
    fetch_count = 0    # 새로 본문을 수집해 본 횟수
    for candidate in ranked:
        if len(selected) + len(result["reused_urls"]) >= config["max_articles_per_question"]:
            break
        url = candidate["url"]
        # 이미 저장된 기사는 재사용으로 기록만 하고 본문은 받지 않는다.
        if url in known_urls:
            result["reused_urls"].append(url)
            result["collection_log"].append({"url": url, "status": "기존 수집본 재사용", "reason": ""})
            continue
        # 신규 본문 수집 시도 상한에 도달하면 종료
        if fetch_count >= config["max_fetch_per_question"]:
            break
        fetch_count += 1
        art = prefetched[url]
        # 채택 조건 검사: 정제 검증 오류 → 이미 채택한 기사와 같은 본문인지. reason이 비어 있으면 채택
        reason = ""
        check = validate_record_object(art)
        if check["errors"]:
            reason = "정제 검증 오류: " + " / ".join(check["errors"])
            if art.warnings:
                reason += " (" + " / ".join(map(str, art.warnings)) + ")"
        else:
            digest = hashlib.sha256(art.body.lower().encode("utf-8")).hexdigest()
            if digest in seen_body_digests:
                reason = "이미 채택한 근거 기사와 정제 본문이 같습니다."
            else:
                seen_body_digests.add(digest)
        # 수집 이력 기록 (reason이 있으면 채택하지 않은 것)
        result["collection_log"].append({"url": url,
            "status": "수집 실패" if reason else "수집 완료", "reason": reason})
        if reason:
            continue
        selected.append(art)    # 채택: 기사 목록에 추가
    return result

# CELL 8. 질문 → 관련 기사 수집 (collect_articles 정의)

def collect_articles(question, known_urls, generator):
    """질문 한 건에 대해 LLM 검색어 생성 후 네이버 관련 기사 수집을 실행하고 결과 dict를 반환한다."""
    question = question.strip()
    return collect_naver_related_articles(
        question_text=question,
        config=RELATED_NEWS_CONFIG,
        known_urls=known_urls,
        generator=generator,
    )
