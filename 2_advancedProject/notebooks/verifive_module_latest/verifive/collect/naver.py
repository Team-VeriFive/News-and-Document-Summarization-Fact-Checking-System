# 질문 → 네이버 관련 기사 수집 (CELL 4 검색어·검색 → CELL 5 본문 추출 → CELL 8 채택 → CELL 9 진입점)
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
import hashlib
import html as htmlmod
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from unicodedata import normalize
from urllib.parse import urlparse, parse_qs

import requests
from bs4 import BeautifulSoup

from ..article import Article
from ..database import DATABASE
from .clean import _apply_cleaning, validate_record_object
from .config import HEADERS, NAVER_BODY_SELECTOR, NAVER_RELATED_API_URL, RELATED_NEWS_CONFIG


# CELL 4. 키워드 추출과 네이버 관련 기사 검색 유틸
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
    # question_text : 질문, max_queries : CELL 2 RELATED_NEWS_CONFIG, generator : LLM
    try:
        raw, _ = generator.generate([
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
            oid, aid = query.get("oid", [""])[0], query.get("aid", [""])[0]   # 변경: parse_qs 값은 목록이라 첫 값을 꺼냄
        else:
            return None

        if not (oid.isascii() and aid.isascii() and oid.isdigit() and aid.isdigit()):
            return None

        return "https://" + "n.news." + "naver.com" + f"/article/{oid}/{aid}"
    except ValueError:
        return None

# Drive의 .env에 넣어 둔 NAVER API HUB 인증정보를 읽어 요청 헤더로 만든다.
def _related_api_headers():
    try:
        client_id = os.getenv("NAVER_CLIENT_ID")
        client_secret = os.getenv("NAVER_CLIENT_SECRET")
    except Exception:
        raise RuntimeError(
            "Drive의 .env에 NAVER API HUB의 NAVER_CLIENT_ID와 "
            "NAVER_CLIENT_SECRET을 넣으세요."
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


# CELL 5. HTML 수집·메타데이터 추출 유틸, 네이버 기사 URL → Article 추출 (extract_from_url)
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


# CELL 8. 검색 계획 수립과 네이버 관련 기사 수집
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


# CELL 9. 질문 → 관련 기사 수집 (collect_articles 정의)
def collect_articles(question, known_urls, generator):
    question = question.strip()
    question_id = None
    try:
        with DATABASE.connect() as conn, conn.cursor() as cur: # DB에 연동
            # DB의 컬럼명은 public_id → RETURNING도 public_id
            cur.execute(
                "INSERT INTO evaluation.questions (question_text) VALUES (%s) RETURNING public_id", # INSERT INTO = DB에 연결하는부분  , evaluation.questions = 질문데이터가 들어갈 DB테이블경로
                (question,),
            )
            question_id = cur.fetchone()[0]
    except Exception as exc:
        import traceback
        traceback.print_exc() # 어디서 예러가 났는지 정보 출력
        print(f"⚠ 질문 DB 저장 실패 → 대화기록에 남지 않습니다: {exc}")

    collected = collect_naver_related_articles(
        question_text=question,
        config=RELATED_NEWS_CONFIG,
        known_urls=known_urls,
        generator=generator,
    )
    # UUID 객체는 JSON 직렬화가 안 되므로 문자열로 변환
    collected["question_id"] = str(question_id) if question_id else None
    return collected
