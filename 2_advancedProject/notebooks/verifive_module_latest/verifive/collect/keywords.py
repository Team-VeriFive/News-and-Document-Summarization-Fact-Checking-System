# CELL 4. 키워드 추출과 네이버 관련 기사 검색 유틸
# 처리 흐름 ②-1: LLM 검색어 생성 → 네이버 뉴스 검색 API 호출 → 후보 URL
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
import html as htmlmod
import os
import re
import time
from unicodedata import normalize
from urllib.parse import urlparse, parse_qs

import requests

from .config import NAVER_RELATED_API_URL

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
            oid, aid = query.get("oid", [""]), query.get("aid", [""])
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
