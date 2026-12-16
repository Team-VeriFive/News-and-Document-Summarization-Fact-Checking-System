"""네이버 관련 기사 수집과 수집처 구현. 노트북 CELL 8(collect_naver_related_articles), CELL 9(collect_articles),
CELL 21(NaverNewsSource)을 합쳤다.

처리 흐름 (질문 한 건 → 근거 기사 목록):
  build_search_plan (LLM 검색어·키워드) → search_api (네이버 검색 → 후보 URL)
  → extract_from_url (HTML 수집·메타데이터·정제) → validate_record_object (채택 심사)
"""
from __future__ import annotations

import hashlib
from concurrent.futures import ThreadPoolExecutor

from ..domain import Article, CollectResult
from ..interfaces import ArticleSource
from ..settings import RelatedNewsConfig
from .extractor import extract_from_url
from .naver_api import (RelatedNewsAPIError, api_headers, build_search_plan, naver_url, normalize_text,
                        search_api, search_text)
from .validator import validate_record_object


def collect_naver_related_articles(question_text, config, known_urls, generator):
    """질문 한 건에 대해 네이버 뉴스를 검색해 근거로 쓸 관련 기사를 수집하고, 이력과 함께 dict로 반환한다.
    config: RelatedNewsConfig
    known_urls: 이미 저장된 기사 URL. 본문을 다시 받지 않고 재사용으로 처리한다.
    generator: TextGenerator. LLM으로 검색어를 생성한다.
    반환 키: question(검색 계획), related_articles(새로 수집한 Article), reused_urls(재사용한 URL),
            search_log(검색 이력), collection_log(후보 제외·본문 수집 이력)"""
    plan = build_search_plan(question_text, config, generator=generator)
    # 반환용 결과 틀
    result = {"question": plan, "related_articles": [], "reused_urls": [],
              "search_log": [], "collection_log": []}

    headers = api_headers()            # 인증정보 읽기 (없으면 여기서 오류)
    known_urls = set(known_urls)       # 이미 저장된 기사 URL
    seen_body_digests = set()          # 정제 본문이 같은 기사가 근거로 중복 채택되는 것을 막는 용도
    selected = result["related_articles"]    # 이번에 새로 채택한 기사 목록 (결과 dict의 같은 리스트)
    candidates = {}    # {정규화한 기사 URL: 후보 정보} — 여러 검색어에서 나온 같은 기사는 하나로 합침

    # 1) 검색어마다 검색 API를 호출해 네이버 뉴스 URL 후보를 모은다.
    for query in plan["queries"]:
        # 치명적 오류(인증 등)는 전체 중단, 그 외 실패는 이력에 기록하고 다음 검색어로 넘어감
        try:
            hits = search_api(query, headers, config)
        except RelatedNewsAPIError as exc:
            if exc.fatal:
                raise
            result["search_log"].append({"query": query,
                "status": "검색 실패", "count": 0, "reason": str(exc)})
            continue
        result["search_log"].append({"query": query,
            "status": "검색 완료", "count": len(hits), "reason": ""})
        for rank, hit in enumerate(hits, start=1):
            # originallink는 출처 정보로만 보관하며 본문 수집에는 사용하지 않습니다.
            url = naver_url(hit.get("link"))
            # 지원하지 않는 주소(네이버 뉴스가 아닌 링크 등)는 후보에서 제외하고 이력에 남김
            if not url:
                result["collection_log"].append({
                    "url": hit.get("link") or "", "status": "후보 제외",
                    "reason": "지원하는 네이버 뉴스 기사 URL이 아닙니다."})
                continue
            title = search_text(hit.get("title"))
            description = search_text(hit.get("description"))
            searchable = normalize_text(title + " " + description)
            # 검색 결과의 제목·요약에 실제로 들어 있는 키워드 (후보 정렬에 사용)
            matched = [term for term in plan["keywords"]
                       if normalize_text(term) in searchable]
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
                if c["url"] not in known_urls][:config.max_fetch_per_question]
    with ThreadPoolExecutor(max(1, len(to_fetch))) as pool:
        prefetched = dict(zip(to_fetch, pool.map(_prefetch, to_fetch)))

    # 4) 후보를 순서대로 훑으며 재사용·신규 채택 여부를 결정한다. (채택 수가 max_articles_per_question에 도달하면 중단)
    fetch_count = 0    # 새로 본문을 수집해 본 횟수
    for candidate in ranked:
        if len(selected) + len(result["reused_urls"]) >= config.max_articles_per_question:
            break
        url = candidate["url"]
        # 이미 저장된 기사는 재사용으로 기록만 하고 본문은 받지 않는다.
        if url in known_urls:
            result["reused_urls"].append(url)
            result["collection_log"].append({"url": url, "status": "기존 수집본 재사용", "reason": ""})
            continue
        # 신규 본문 수집 시도 상한에 도달하면 종료
        if fetch_count >= config.max_fetch_per_question:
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


class NaverNewsSource(ArticleSource):
    """네이버 뉴스 수집처.

    generator: TextGenerator (검색어 생성용 LLM)
    config: RelatedNewsConfig (생략하면 기본값)
    question_log: 질문 기록 객체 (record(question) 사용). 생략하면 기록하지 않는다.
    """

    def __init__(self, generator, config=None, question_log=None):
        self.__generator = generator
        self.__config = config if config is not None else RelatedNewsConfig()
        self.__question_log = question_log

    def collect(self, text, known_article_ids):
        question = text.strip()
        # 질문을 기록용으로 저장한다. 기록 객체는 실패해도 예외를 내지 않는다.
        if self.__question_log is not None:
            self.__question_log.record(question)
        raw = collect_naver_related_articles(
            question_text=question,
            config=self.__config,
            known_urls=known_article_ids,
            generator=self.__generator,
        )
        return CollectResult(
            question=raw["question"],
            articles=raw["related_articles"],
            reused_article_ids=set(raw["reused_urls"]),
        )
