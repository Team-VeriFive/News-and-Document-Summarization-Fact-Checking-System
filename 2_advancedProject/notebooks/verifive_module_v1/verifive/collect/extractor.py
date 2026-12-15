"""HTML 수집·메타데이터 추출, 네이버 기사 URL → Article. 노트북 CELL 5 (브리핑 추출 제외)."""
from __future__ import annotations

import re
import time

import requests

from ..domain import Article
from .cleaner import apply_cleaning

# 봇 차단을 피하기 위해 일반 브라우저처럼 보이도록 User-Agent를 지정한 요청 헤더
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
}

# 네이버 기사 본문이 들어 있는 영역의 CSS 선택자
NAVER_BODY_SELECTOR = "#dic_area"


def _naver_press(soup):
    """네이버 기사 페이지에서 언론사명 추출 (찾지 못하면 None)."""
    # 로고 이미지가 있으면 그 alt 값을 우선 사용
    logo = soup.select_one(".media_end_head_top_logo img[alt]")
    if logo and logo.get("alt", "").strip():
        return logo["alt"].strip()
    # 이미지 대신 텍스트 로고를 쓰는 언론사
    text_logo = soup.select_one(".media_end_head_top_logo_text")
    if text_logo and text_logo.get_text(" ", strip=True):
        return text_logo.get_text(" ", strip=True)
    return None


def _fetch_html(url, timeout=5, attempts=2):
    """URL의 HTML을 받아 문자열로 반환한다. HTTP 오류 응답(4xx·5xx)은 재시도 없이 바로 예외가 된다."""
    for attempt in range(attempts):
        try:
            r = requests.get(url, headers=HEADERS, timeout=timeout)
            r.raise_for_status()
            # 인코딩 정보가 없거나 기본값(ISO-8859-1)이면 본문에서 추정한 인코딩으로 바꿔 한글 깨짐을 막는다.
            if r.encoding is None or r.encoding.lower() == "iso-8859-1":
                r.encoding = r.apparent_encoding
            return r.text
        except (requests.Timeout, requests.ConnectionError):
            if attempt + 1 >= attempts:
                raise
            time.sleep(1)


def _meta(soup, *names):
    """<meta> 태그에서 content 값을 찾는다. property 또는 name이 일치하는 첫 값 (예: og:title). 없으면 None."""
    for n in names:
        tag = soup.find("meta", attrs={"property": n}) or soup.find("meta", attrs={"name": n})
        if tag and tag.get("content"):
            return tag["content"].strip()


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
    return parse_naver_article(art, page)


def parse_naver_article(art: Article, page: str) -> Article:
    """받아 온 네이버 기사 HTML에서 메타데이터·본문을 추출해 art에 채운다. (노트북 extract_from_url의 파싱 부분)"""
    from bs4 import BeautifulSoup   # HTML 파싱할 때만 불러온다

    soup = BeautifulSoup(page, "lxml")    # lxml 파서로 HTML 파싱

    # 본문 영역(#dic_area)을 찾아 불필요한 요소를 제거한 뒤 텍스트만 추출
    node = soup.select_one(NAVER_BODY_SELECTOR)
    if node:
        for related in node.find_all("div", recursive=False):
            if related.find("figure") and re.search(r"https?://", related.get_text(" ", strip=True)):
                related.decompose()  # 본문 뒤에 붙은 관련 기사 카드(사진과 링크 주소가 있는 div) 제거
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
    apply_cleaning(art, body)

    # 발행일·언론사 값이 비어 있으면 경고 추가
    for ok, msg in [(art.published_at, "발행일 추출 실패: 수동 입력 필요 (상대 시점 해석 불가)"), (art.press, "언론사 추출 실패")]:
        if not ok:
            art.warnings.append(msg)
    return art
