"""검색어 생성과 네이버 뉴스 검색 API. 노트북 CELL 4.

처리 흐름: LLM 검색어 생성 → 네이버 뉴스 검색 API 호출 → 후보 URL
"""
from __future__ import annotations

import html as htmlmod
import os
import re
import time
from unicodedata import normalize
from urllib.parse import parse_qs, urlparse

import requests

# 관련 기사 검색에 쓰는 NAVER API HUB 뉴스 검색 API 주소.
# 인증정보(NAVER_CLIENT_ID, NAVER_CLIENT_SECRET)는 코드에 적지 않고 .env에서 읽는다.
NAVER_RELATED_API_URL = "https://naverapihub.apigw.ntruss.com/search/v1/news"

_QUERY_GEN_SYSTEM_PROMPT = """당신은 한국어 뉴스 검색어 추출기입니다.
사용자의 질문이나 주장을 검증하기 위해 네이버 뉴스 API에서 관련 기사를 찾기 위한 검색어 3개를 만드세요.

규칙:
1. 반드시 사용자 입력에 포함된 핵심 명사, 고유명사, 수치만 조합해 검색어를 만드세요. 입력에 없는 새로운 개념, 상위어, 배경 단어를 임의로 만들어내지 마세요.
2. 모든 검색어에는 질문의 핵심 주체(인물, 기업, 기관, 대상)가 반드시 포함되어야 합니다.
3. 각 검색어는 2~3개의 단어를 공백으로 구분해 작성하세요. (조사, 어미, 문장 형태 금지)
4. 3개의 검색어는 입력 내 핵심 단어들의 조합을 조금씩 달리해 구성하되, 본래 의도를 벗어나지 마세요.
5. 한 줄에 검색어 하나씩, 번호나 글머리표(-, *) 없이 순수 검색어만 3줄 출력하세요."""


def _llm_build_queries(question_text, max_queries, generator):
    """질문을 LLM에 전달해 뉴스 검색용 검색어 목록을 만든다. 실패하면 질문 원문 하나를 쓴다.
    generator: TextGenerator (generate(messages) 공개 메서드 사용)"""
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
        print(f"[오류] LLM 검색어 생성 실패: {e}")
        return [question_text]         # 실패 시 원문으로라도 검색


def build_search_plan(question_text, config, generator):
    """LLM으로 검색어를 만들고, 그 검색어 속 단어들을 후보 채점용 키워드로 뽑는다.
    config: settings.RelatedNewsConfig"""
    queries = _llm_build_queries(question_text, config.max_queries, generator)

    # LLM이 만든 검색어에서 공백 단위로 개별 단어를 뽑아 후보 기사 제목·요약 채점(matched_keywords)에 사용
    selected_keywords, kept_keys = [], []
    for q in queries:
        for word in q.split():
            key = normalize_text(word)
            if len(key) >= 2 and key not in kept_keys:
                kept_keys.append(key)
                selected_keywords.append(word)
            if len(selected_keywords) >= config.max_keywords:
                break
        if len(selected_keywords) >= config.max_keywords:
            break

    return {
        "question_text": question_text,
        "keywords": selected_keywords,
        "queries": queries,
    }


class RelatedNewsAPIError(RuntimeError):
    """검색 API 오류. fatal=True(인증 등)이면 수집 전체를 중단한다."""

    def __init__(self, message, fatal=False):
        super().__init__(message)
        self.fatal = fatal


def normalize_text(value):
    """중복 제거 및 매칭용 표기 통일 (AI와 ａｉ, OpenAI와 openai를 같은 키워드로)."""
    return " ".join(normalize("NFKC", value).casefold().split())


def search_text(value):
    """검색 결과 제목·요약에서 강조 태그 <b>를 지우고 HTML 기호를 푼다."""
    value = str(value or "").replace("<b>", "").replace("</b>", "")
    return " ".join(htmlmod.unescape(value).split())


def naver_url(value):
    """네이버 뉴스/연예/스포츠 기사 URL을 https://n.news.naver.com/article/{oid}/{aid} 형태로 통일. 지원하지 않으면 None."""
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


def api_headers():
    """.env에 넣어 둔 NAVER API HUB 인증정보를 읽어 요청 헤더로 만든다."""
    client_id = os.getenv("NAVER_CLIENT_ID")
    client_secret = os.getenv("NAVER_CLIENT_SECRET")
    if not client_id or not client_secret:
        raise ValueError("네이버 API 인증정보가 비어 있습니다. .env에 NAVER_CLIENT_ID와 NAVER_CLIENT_SECRET을 넣으세요.")
    return {"X-NCP-APIGW-API-KEY-ID": client_id, "X-NCP-APIGW-API-KEY": client_secret}


def search_api(query, headers, config):
    """검색어 하나로 네이버 뉴스 검색 API를 호출해 결과 항목(items) 목록을 반환한다.
    연결 실패·시간 초과·429·5xx는 재시도하고, 인증 오류와 그 밖의 HTTP 오류는 fatal로 중단한다."""
    params = {"query": query, "display": config.results_per_query,
              "start": 1, "sort": "sim", "format": "json"}
    reason = "검색 API 요청 실패"
    for attempt in range(config.attempts):
        time.sleep(config.request_interval)
        try:
            response = requests.get(NAVER_RELATED_API_URL, headers=headers, params=params,
                                    timeout=config.timeout, allow_redirects=False)
        except (requests.Timeout, requests.ConnectionError):
            reason = "검색 API 연결 실패 또는 시간 초과"
        else:
            status = response.status_code
            if status == 200:
                try:
                    data = response.json()
                except ValueError:
                    raise RelatedNewsAPIError("검색 API 응답이 올바른 JSON이 아닙니다.") from None
                if not isinstance(data, dict) or not isinstance(data.get("items"), list):
                    raise RelatedNewsAPIError("검색 API 응답에 items 목록이 없습니다.")
                return data["items"]
            if status in (401, 403):
                raise RelatedNewsAPIError(
                    f"네이버 API 인증 또는 권한 오류(HTTP {status}). "
                    "NAVER API HUB용 키와 뉴스 API 이용 설정을 확인하세요.", fatal=True)
            reason = f"검색 API HTTP {status}"
            if status != 429 and not 500 <= status < 600:
                raise RelatedNewsAPIError(reason, fatal=True)
        if attempt + 1 < config.attempts:
            time.sleep(2 ** attempt)
    raise RelatedNewsAPIError(f"{reason}: {config.attempts}회 시도 후 중단")
