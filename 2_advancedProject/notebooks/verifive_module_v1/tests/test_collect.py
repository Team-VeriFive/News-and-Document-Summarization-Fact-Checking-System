"""수집 계층(collect) 시험. 같은 입력에 대해 노트북 셀 코드와 결과가 같은지 비교한다."""
import html as htmlmod
import importlib.util
import os
import re
import time
import unittest
from dataclasses import asdict
from typing import Any
from unicodedata import normalize
from unittest import mock
from urllib.parse import parse_qs, urlparse

import requests

from tests import notebook
from verifive.collect import NaverNewsSource
from verifive.collect import cleaner, extractor, naver_api, naver_source, validator
from verifive.domain import Article, CollectResult
from verifive.settings import RelatedNewsConfig

HAS_BS4 = importlib.util.find_spec("bs4") is not None and importlib.util.find_spec("lxml") is not None

SAMPLE_BODIES = [
    "(서울=연합뉴스) 홍길동 기자 = 정부가 내년 예산안을 발표했다. 총 지출은 677조원이다.\n"
    "사진=연합뉴스\n▶ 제보는 카카오톡 okjebo\n정부가 내년 예산안을 발표했다. 총 지출은 677조원이다.\n"
    "문의 010-1234-5678, test@example.com\n무단전재 및 재배포 금지\n끝",
    "[머니투데이 김철수 기자] 반도체 수출이 늘었다．＂U.S. 시장\u00a0비중\u200b도 커졌다！\n\n"
    "1. 첫째 항목. 2. 둘째 항목.\n<사진> 공장 전경 (사진)\n(01:23)\n일반영상",
    "제목과 같은 문장\n본문 첫 문단입니다. Mr. Kim said yes. 두 번째 문장입니다.\n"
    "※ 우울감 등 말하기 어려운 고민이 있거나 자살예방 상담전화 ☎109",
]
SAMPLE_URLS = [
    "https://n.news.naver.com/article/001/0012345678",
    "https://n.news.naver.com/mnews/article/023/0003912345?sid=101",
    "https://news.naver.com/main/read.naver?oid=001&aid=0012345678",
    "https://m.sports.naver.com/article/117/0003861234",
    "https://example.com/article/001/0012345678",
    "ftp://n.news.naver.com/article/001/1",
    "https://user:pw@n.news.naver.com/article/001/1",
    "https://news.naver.com/main/read.naver?oid=abc&aid=1",
    None, "",
]


class FakeGenerator:
    """노트북은 _generate(), 모듈은 generate()를 부르므로 둘 다 제공한다."""

    def __init__(self, text):
        self.text = text
        self.calls = 0

    def generate(self, messages):
        self.calls += 1
        if isinstance(self.text, Exception):
            raise self.text
        return self.text, {}

    _generate = generate


def notebook_namespace():
    ns = {"re": re, "htmlmod": htmlmod, "normalize": normalize, "urlparse": urlparse, "parse_qs": parse_qs,
          "os": os, "time": time, "requests": requests, "Any": Any, "Article": Article,
          "KOREA_MIN_BODY_CHARS": 200}
    return notebook.run_cells(ns, "# CELL 3.", "# CELL 4.", "# CELL 6.", "# CELL 7.")


@unittest.skipUnless(notebook.available(), "원본 노트북 없음")
class NotebookParityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nb = notebook_namespace()

    def test_clean_news_body_same_as_notebook(self):
        for body in SAMPLE_BODIES:
            for meta in ({"title": "제목과 같은 문장", "press": None}, {"title": None, "press": "연합뉴스"}):
                with self.subTest(body=body[:20], meta=meta):
                    self.assertEqual(cleaner.clean_news_body(body, meta), self.nb["clean_news_body"](body, meta))

    def test_cleaning_actually_changes_text(self):
        body, log = cleaner.clean_news_body(SAMPLE_BODIES[0], {"title": None})
        self.assertNotIn("010-1234-5678", body)
        self.assertNotIn("무단전재", body)
        self.assertTrue(log)

    def test_naver_url_same_as_notebook(self):
        for url in SAMPLE_URLS:
            with self.subTest(url=url):
                self.assertEqual(self.outcome(naver_api.naver_url, url), self.outcome(self.nb["_related_naver_url"], url))

    def test_read_naver_url_raises_like_notebook(self):
        # 노트북 원래 버그: parse_qs가 리스트를 돌려줘 read.naver 형식 URL에서 AttributeError. 동작을 그대로 옮겼다.
        url = "https://news.naver.com/main/read.naver?oid=001&aid=0012345678"
        with self.assertRaises(AttributeError):
            naver_api.naver_url(url)

    @staticmethod
    def outcome(func, value):
        """반환값 또는 예외 종류. 노트북과 같은 예외를 내는지도 비교하기 위함."""
        try:
            return func(value)
        except Exception as exc:
            return type(exc)

    def test_text_helpers_same_as_notebook(self):
        for value in ["<b>ＡＩ</b> 반도체 &amp; OpenAI", "  여러   공백  ", ""]:
            self.assertEqual(naver_api.search_text(value), self.nb["_related_search_text"](value))
            self.assertEqual(naver_api.normalize_text(value), self.nb["_related_normalize_text"](value))

    def test_build_search_plan_same_as_notebook(self):
        nb_config = self.nb["RELATED_NEWS_CONFIG"]
        self.assertEqual(asdict(RelatedNewsConfig()), nb_config)
        outputs = ["1. 삼성전자 반도체\n- 삼성전자 수출\n삼성전자 반도체\n\"삼성 실적\"", "", RuntimeError("LLM 오류")]
        for text in outputs:
            with self.subTest(text=str(text)[:15]), mock.patch("builtins.print"):
                self.assertEqual(naver_api.build_search_plan("삼성전자 반도체 수출?", RelatedNewsConfig(), FakeGenerator(text)),
                                 self.nb["build_search_plan"]("삼성전자 반도체 수출?", nb_config, FakeGenerator(text)))

    def test_validate_same_as_notebook(self):
        cases = [Article(title="t", body="b"), Article(title="", body="b"), Article(title="t", body=" "),
                 Article(title="t", body="짧음", doc_type="gov_briefing")]
        for art in cases:
            self.assertEqual(validator.validate_record_object(art), self.nb["validate_record_object"](art))


class FakeResponse:
    def __init__(self, status, data=None):
        self.status_code = status
        self._data = data

    def json(self):
        if self._data is None:
            raise ValueError("not json")
        return self._data


class SearchApiTest(unittest.TestCase):
    CONFIG = RelatedNewsConfig(attempts=3, request_interval=0)

    def call(self, responses):
        with mock.patch.object(naver_api.requests, "get", side_effect=responses), \
             mock.patch.object(naver_api.time, "sleep"):
            return naver_api.search_api("q", {}, self.CONFIG)

    def test_success(self):
        self.assertEqual(self.call([FakeResponse(200, {"items": [{"link": "x"}]})]), [{"link": "x"}])

    def test_retry_then_success(self):
        self.assertEqual(self.call([FakeResponse(500), requests.Timeout(), FakeResponse(200, {"items": []})]), [])

    def test_auth_error_is_fatal(self):
        with self.assertRaises(naver_api.RelatedNewsAPIError) as ctx:
            self.call([FakeResponse(401)])
        self.assertTrue(ctx.exception.fatal)

    def test_gives_up_after_attempts(self):
        with self.assertRaises(naver_api.RelatedNewsAPIError) as ctx:
            self.call([FakeResponse(429)] * 3)
        self.assertFalse(ctx.exception.fatal)

    def test_api_headers_missing_raises(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                naver_api.api_headers()


def make_hits():
    base = "https://n.news.naver.com/article/001/000000000"
    return {
        "삼성전자 반도체": [{"link": base + "1", "title": "<b>삼성전자</b> 반도체 호황", "description": ""},
                         {"link": "https://example.com/x", "title": "외부", "description": ""},
                         {"link": base + "2", "title": "삼성전자 소식", "description": "반도체"}],
        "삼성전자 수출": [{"link": base + "2", "title": "삼성전자 수출", "description": ""},
                       {"link": base + "3", "title": "날씨", "description": ""},
                       {"link": base + "4", "title": "삼성전자 수출 반도체", "description": ""}],
    }


def fake_extract(url):
    if url.endswith("3"):
        return Article(url=url, title="", body="", warnings=["본문 없음"])
    if url.endswith("4"):
        return Article(url=url, title="중복", body="같은 본문")
    return Article(url=url, title="제목" + url[-1], body="같은 본문" if url.endswith("2") else "본문" + url[-1])


@unittest.skipUnless(notebook.available(), "원본 노트북 없음")
class CollectFlowParityTest(unittest.TestCase):
    """후보 정렬·재사용·중복 본문 제외·수집 상한까지 노트북 CELL 8과 같은 결과인지 확인한다."""

    def run_both(self, known_urls, config):
        hits = make_hits()
        generator_text = "삼성전자 반도체\n삼성전자 수출"
        search = lambda query, headers, cfg: hits[query]

        nb = notebook_namespace()
        notebook.run_cells(nb, "# CELL 8.")
        nb.update(_related_search_api=search, extract_from_url=fake_extract, _related_api_headers=lambda: {},
                  ThreadPoolExecutor=naver_source.ThreadPoolExecutor, hashlib=naver_source.hashlib)
        nb_result = nb["collect_naver_related_articles"]("질문", asdict(config), known_urls, FakeGenerator(generator_text))

        with mock.patch.object(naver_source, "search_api", search), \
             mock.patch.object(naver_source, "extract_from_url", fake_extract), \
             mock.patch.object(naver_source, "api_headers", lambda: {}):
            mod_result = naver_source.collect_naver_related_articles("질문", config, known_urls, FakeGenerator(generator_text))
        return mod_result, nb_result

    def test_same_result_without_known(self):
        mod, nb = self.run_both(set(), RelatedNewsConfig())
        self.assertEqual(mod, nb)
        # 정렬: 2번(일치 키워드 3개, 1위) → 4번(본문이 2번과 같아 제외) → 1번 → 3번(제목·본문 없음, 검증 실패로 제외)
        self.assertEqual([a.url[-1] for a in mod["related_articles"]], ["2", "1"])

    def test_same_result_with_known_and_small_limits(self):
        for known, cfg in [({"https://n.news.naver.com/article/001/0000000002"}, RelatedNewsConfig()),
                           (set(), RelatedNewsConfig(max_articles_per_question=1)),
                           (set(), RelatedNewsConfig(max_fetch_per_question=2, max_articles_per_question=5))]:
            with self.subTest(known=known, cfg=cfg):
                mod, nb = self.run_both(known, cfg)
                self.assertEqual(mod, nb)


class NaverNewsSourceTest(unittest.TestCase):
    def test_collect_records_question_and_converts_result(self):
        raw = {"question": {"queries": ["q"], "keywords": ["k"]}, "related_articles": [Article(url="u1")],
               "reused_urls": ["u2", "u2"], "search_log": [], "collection_log": []}
        log = mock.Mock()
        generator = FakeGenerator("")
        source = NaverNewsSource(generator, question_log=log)
        with mock.patch.object(naver_source, "collect_naver_related_articles", return_value=raw) as collect:
            result = source.collect("  질문  ", {"u2"})
        log.record.assert_called_once_with("질문")
        self.assertEqual(collect.call_args.kwargs["question_text"], "질문")
        self.assertEqual(collect.call_args.kwargs["known_urls"], {"u2"})
        self.assertIs(collect.call_args.kwargs["generator"], generator)
        self.assertEqual(result, CollectResult(question=raw["question"], articles=raw["related_articles"],
                                               reused_article_ids={"u2"}))

    def test_collect_without_question_log(self):
        raw = {"question": {}, "related_articles": [], "reused_urls": []}
        with mock.patch.object(naver_source, "collect_naver_related_articles", return_value=raw):
            self.assertEqual(NaverNewsSource(FakeGenerator("")).collect("q", set()).articles, [])


NAVER_HTML = """<html><head><meta property="og:title" content="기사 제목"><title>t</title></head><body>
<div class="media_end_head_top_logo"><img alt="연합뉴스"></div>
<span class="media_end_head_info_datestamp_time" data-date-time="2026-12-01 09:00:00"></span>
<article id="dic_area">첫 문단 <b>굵게</b> 이어짐.<br>
<span class="end_photo_org"><img src="x"><em class="img_desc">사진 설명</em></span>
<div><figure></figure>관련 https://n.news.naver.com/x</div>
둘째 문단입니다.<script>bad()</script></article></body></html>"""


@unittest.skipUnless(HAS_BS4 and notebook.available(), "bs4·lxml 없음 (Colab에서 실행)")
class ExtractorParityTest(unittest.TestCase):
    def test_parse_same_as_notebook(self):
        from bs4 import BeautifulSoup
        nb = notebook_namespace()
        nb.update(BeautifulSoup=BeautifulSoup, _apply_cleaning=nb["_apply_cleaning"])
        notebook.run_cells(nb, "# CELL 5.")
        with mock.patch.object(extractor, "_fetch_html", return_value=NAVER_HTML):
            mod = extractor.extract_from_url("u")
        nb["_fetch_html"] = lambda url: NAVER_HTML
        self.assertEqual(mod, nb["extract_from_url"]("u"))
        self.assertEqual((mod.title, mod.press), ("기사 제목", "연합뉴스"))


if __name__ == "__main__":
    unittest.main()
