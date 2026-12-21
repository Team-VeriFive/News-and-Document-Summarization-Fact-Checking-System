# CELL 5. HTML 수집·메타데이터 추출 유틸, 네이버 기사 URL → Article 추출 (extract_from_url)
# 처리 흐름 ②-2: 후보 URL → HTML 수집 → Article (본문 정제는 CELL 6 호출)
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
import html as htmlmod
import re
import time

import requests
from bs4 import BeautifulSoup

from ..article import Article
from .clean import _apply_cleaning
from .config import HEADERS, NAVER_BODY_SELECTOR, KOREA_BODY_SELECTOR, KOREA_HEADER_SELECTOR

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

_KOREA_DATE = re.compile(r"^(\d{4})\.(\d{2})\.(\d{2})$")
_KOREA_HEADER_NOISE = ("본문듣기", "공유", "부처별 뉴스 이동", "목록")
# korea.kr 에서 정부 브리핑 자료 추출해오기.
def extract_from_korea_briefing(url: str) -> Article:
    """정책브리핑 브리핑 URL 한 건 → Article (제목·작성일·발표자·정제 본문)"""
    art = Article(url=url, doc_type="gov_briefing")
    try:
        page = _fetch_html(url)
    except Exception as e:
        art.warnings.append(f"페이지 가져오기 실패: {e}")
        return art
    soup = BeautifulSoup(page, "lxml")
    node = soup.select_one(KOREA_BODY_SELECTOR)
    if not node:
        art.warnings.append("본문 영역을 찾지 못했습니다: korea.kr 페이지 구조 변경일 수 있습니다.")
        return art
    for junk in node.select("script, style"):
        junk.decompose()
    body = node.get_text("\n", strip=True)
    art.title = _meta(soup, "og:title", "twitter:title") or (soup.title.string if soup.title else None)
    if art.title:
        art.title = " ".join(htmlmod.unescape(art.title).split())     # &middot; &quot; 같은 HTML 기호를 일반 문자로, 공백 정리
    header = soup.select_one(KOREA_HEADER_SELECTOR)
    strings = list(header.stripped_strings) if header else []
    m = _KOREA_DATE.match(strings[0]) if strings else None
    art.published_at = f"{m[1]}-{m[2]}-{m[3]}" if m else None     # 2026.11.11 → 2026-11-11
    art.press = strings[1] if len(strings) > 1 and strings[1] not in _KOREA_HEADER_NOISE else None
    if art.press:
        art.press = " ".join(art.press.split())
    _apply_cleaning(art, body)
    for ok, msg in [(art.published_at, "작성일 추출 실패"), (art.press, "발표자·부처 추출 실패")]:
        if not ok:
            art.warnings.append(msg)
    return art
