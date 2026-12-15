"""생성 계층(rag) 시험. 같은 가짜 생성 함수(backend)로 노트북 CELL 16~19, cell 23 판정과 결과가 같은지 비교한다."""
import ast
import re
import threading
import time
import traceback
import unittest
from types import SimpleNamespace
from unittest import mock
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from tests import notebook
from verifive import interfaces
from verifive.rag import ClaimJudge, RAGGenerator
from verifive.rag import checks, prompts, sources
from verifive.settings import GenerationConfig


def hit(cid, url, text, source_type="related", title="제목", article_id=None):
    return {"chunk_id": cid, "article_id": article_id or url, "text": text, "source_type": source_type,
            "metadata": {"title": title, "url": url, "press": "언론", "published_at": "2026-12-01 09:00:00"}}


HITS = [
    hit("c1", "https://n.news.naver.com/article/1/1?utm_source=x#top", "수출이 3.5% 늘어 1,200억원을 기록했다."),
    hit("c2", "https://n.news.naver.com/article/1/2", "정부는 지원을 확대한다."),
    hit("c3", "https://n.news.naver.com/article/1/1", "같은 기사의 두 번째 청크 2026년."),
    hit("c4", "https://n.news.naver.com/article/9/9", "검증 대상 기사 본문.", source_type="input"),
    hit("c5", "", "URL 없는 청크", article_id="a5"),
]

ANSWERS = [
    "수출이 3.5% 늘었습니다. [근거 1]\n정부가 지원을 확대합니다. [근거 2]",
    "수출이 9% 늘었습니다. [근거 1]",                       # 근거에 없는 숫자
    "인용이 없는 문장입니다.",                               # 인용 없음
    "번호가 틀렸습니다. [근거 7]",                           # 범위 밖 번호
    "형식이 [근거1] 틀렸습니다. [근거 1]",                   # 비표준 인용
    prompts.INSUFFICIENT,
    "   ",
]


def notebook_namespace():
    ns = {"re": re, "urlsplit": urlsplit, "urlunsplit": urlunsplit, "urlencode": urlencode, "parse_qsl": parse_qsl,
          "time": time, "threading": threading, "traceback": traceback}
    notebook.run_cells(ns, "# CELL 16.", "# CELL 17.", "# CELL 18.", "# CELL 19.")
    # cell 23에서 판정 부분만 꺼내 실행한다 (서버 실행 코드는 실행하지 않음)
    c23 = notebook.cell_source("# cell 23.")
    wanted = {"VERDICT_META", "VERDICT_SYSTEM_PROMPT", "_VERDICT_WORD", "_judge_claim"}
    nodes = [n for n in ast.parse(c23).body
             if (isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in wanted)
             or (isinstance(n, ast.FunctionDef) and n.name in wanted)]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<notebook cell 23 판정>", "exec"), ns)
    return ns


def without_time(result):
    """생성 시간(실행마다 다름)을 뺀 결과."""
    if isinstance(result, dict) and isinstance(result.get("generation"), dict):
        result = {**result, "generation": {k: v for k, v in result["generation"].items() if k != "generation_time_ms"}}
    return result


@unittest.skipUnless(notebook.available(), "원본 노트북 없음")
class RagParityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nb = notebook_namespace()

    def test_sources_same_as_notebook(self):
        mod_chunks, nb_chunks = sources.normalize_chunks(HITS), self.nb["normalize_chunks"](HITS)
        self.assertEqual(mod_chunks, nb_chunks)
        mod_sources, nb_sources = sources.group_sources(mod_chunks), self.nb["group_sources"](nb_chunks)
        self.assertEqual(mod_sources, nb_sources)
        # 1번 기사(c1·c3, URL 정규화로 합쳐짐), 2번(c2), 검증 대상(c4, 번호 없음), 3번(c5, URL 없어 article_id로 묶임)
        self.assertEqual([(s["number"], s["chunk_ids"]) for s in mod_sources],
                         [(1, ["c1", "c3"]), (2, ["c2"]), (None, ["c4"]), (3, ["c5"])])
        self.assertEqual(sources.build_prompt(" 질문 ", mod_sources), self.nb["build_prompt"](" 질문 ", nb_sources))
        self.assertEqual(checks.public_sources(mod_sources), self.nb["public_sources"](nb_sources))

    def test_citable_types_option_same_as_notebook(self):
        types = ("related", "input")
        mod = sources.group_sources(sources.normalize_chunks(HITS), types)
        ref = self.nb["group_sources"](self.nb["normalize_chunks"](HITS), types)
        self.assertEqual(mod, ref)
        self.assertEqual(sources.build_prompt("q", mod), self.nb["build_prompt"]("q", ref))

    def test_normalize_chunks_errors_same_as_notebook(self):
        for bad in ("문자열", [{"text": " "}], [1], [SimpleNamespace(page_content="본문", metadata={"url": "u"})]):
            with self.subTest(bad=bad):
                self.assertEqual(self.outcome(sources.normalize_chunks, bad), self.outcome(self.nb["normalize_chunks"], bad))

    def test_validate_answer_same_as_notebook(self):
        citable = [s for s in sources.group_sources(sources.normalize_chunks(HITS)) if s["number"] is not None]
        for answer in ANSWERS:
            with self.subTest(answer=answer[:15]):
                self.assertEqual(checks.validate_answer(answer, citable), self.nb["validate_answer"](answer, citable))

    def test_create_response_same_as_notebook(self):
        for answer in ANSWERS[:6]:
            for hits in (HITS, [HITS[3]], []):
                with self.subTest(answer=answer[:15], hits=len(hits)):
                    backend = lambda messages: answer
                    mod = RAGGenerator(backend=backend).create_response(" 질문 ", hits)
                    ref = self.nb["RAGGenerator"](backend=backend).create_response(" 질문 ", hits)
                    self.assertEqual(without_time(mod), without_time(ref))

    def test_create_plain_response_same_as_notebook(self):
        backend = lambda messages: {"text": " 일반 답변 "}
        mod = RAGGenerator(backend=backend).create_plain_response("질문")
        ref = self.nb["RAGGenerator"](backend=backend).create_plain_response("질문")
        self.assertEqual(without_time(mod), without_time(ref))

    def test_judge_same_as_notebook(self):
        rag = {"answer": "수출이 늘었습니다. [근거 1]"}
        for raw, insufficient in [("TRUE", False), ("판정: false", False), ("NONE", False), ("모름", False),
                                  ("TRUE", True), (RuntimeError("실패"), False)]:
            with self.subTest(raw=raw, insufficient=insufficient), mock.patch("builtins.print"), \
                 mock.patch("traceback.print_exc"):
                backend = (lambda m: (_ for _ in ()).throw(raw)) if isinstance(raw, Exception) else (lambda m: raw)
                mod_gen, nb_gen = RAGGenerator(backend=backend), self.nb["RAGGenerator"](backend=backend)
                self.nb["_get_generator"] = lambda: nb_gen
                self.assertEqual(ClaimJudge(mod_gen).judge("질문", rag, insufficient),
                                 self.nb["_judge_claim"]("질문", rag, {"insufficient": insufficient}))

    @staticmethod
    def outcome(func, value):
        try:
            return func(value)
        except Exception as exc:
            return type(exc), str(exc)


class GeneratorTest(unittest.TestCase):
    def test_follows_interfaces(self):
        self.assertTrue(issubclass(RAGGenerator, interfaces.TextGenerator))
        self.assertTrue(issubclass(RAGGenerator, interfaces.AnswerGenerator))

    def test_generate_uses_config_values(self):
        config = GenerationConfig(model_name="m", revision="r", max_new_tokens=7)
        text, metrics = RAGGenerator(config, backend=lambda m: " 답 ").generate([])
        self.assertEqual(text, "답")
        self.assertEqual((metrics["model"], metrics["revision"], metrics["max_new_tokens"]), ("m", "r", 7))

    def test_empty_answer_raises(self):
        with self.assertRaises(RuntimeError):
            RAGGenerator(backend=lambda m: "  ").generate([])

    def test_load_with_backend_does_nothing(self):
        RAGGenerator(backend=lambda m: "x").load()   # vLLM·torch 없이도 오류 없어야 함

    def test_judge_does_not_call_model_when_insufficient(self):
        generator = mock.Mock()
        self.assertEqual(ClaimJudge(generator).judge("q", {}, True)["verdict"], "INSUFFICIENT")
        generator.generate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
