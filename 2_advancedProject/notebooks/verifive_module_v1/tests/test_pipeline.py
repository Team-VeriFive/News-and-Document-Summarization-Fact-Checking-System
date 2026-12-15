"""응용 계층(pipeline) 시험. 같은 가짜 수집처·청킹·임베딩·저장소·검색기·생성기로 노트북과 결과가 같은지 비교한다."""
import ast
import traceback
import unittest
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field, is_dataclass
from typing import Callable, Optional
from unittest import mock

from tests import notebook
from verifive.domain import Article, CollectResult
from verifive.pipeline import AnswerService, EvidencePipeline
from verifive.settings import AskConfig


class FakeSource:
    def __init__(self, articles, reused=(), queries=("q1",), fail=None):
        self.articles, self.reused, self.queries, self.fail = articles, set(reused), list(queries), fail
        self.calls = []

    def collect(self, text, known_article_ids):
        self.calls.append((text, set(known_article_ids)))
        if self.fail:
            raise self.fail
        return CollectResult(question={"keywords": ["k"], "queries": self.queries},
                             articles=list(self.articles), reused_article_ids=set(self.reused))


class FakeChunker:
    def chunk(self, articles):
        art = articles[0]
        if art.body == "실패":
            raise ValueError("청킹 오류")
        return [] if not art.body else [{"chunk_id": f"{art.url}_0", "article_id": art.url, "text": art.body}]


class FakeEmbedder:
    def __init__(self):
        self.calls = []

    def embed(self, chunks):
        self.calls.append([c["chunk_id"] for c in chunks])
        return "벡터", {"chunks": chunks}


class FakeRepository:
    def __init__(self, known=()):
        self.known = set(known)
        self.added = []

    def known_article_ids(self):
        return set(self.known)

    def add(self, vector_store, embeddings, articles):
        self.added.append(([c["chunk_id"] for c in vector_store["chunks"]], embeddings, [a.url for a in articles]))


ARTICLES = [Article(url="u1", body="본문1"), Article(url="u1", body="중복"), Article(url="u2", body="실패"),
            Article(url="u3", body=""), Article(url="known", body="저장됨"), Article(url="u4", body="본문4")]


def cell21_namespace():
    ns = {"dataclass": dataclass, "field": field, "Callable": Callable, "Optional": Optional,
          "ABC": ABC, "abstractmethod": abstractmethod, "traceback": traceback}
    return notebook.run_cells(ns, "# CELL 21.")


@unittest.skipUnless(notebook.available(), "원본 노트북 없음")
class EvidenceParityTest(unittest.TestCase):
    def run_both(self, method, *args, **source_kwargs):
        outputs = []
        nb = cell21_namespace()
        for make in (lambda **kw: EvidencePipeline(**kw), lambda **kw: nb["EvidencePipeline"](**kw)):
            progress, embedder, repo = [], FakeEmbedder(), FakeRepository(known={"known"})
            source = FakeSource(ARTICLES, **source_kwargs)
            pipeline = make(source=source, chunker=FakeChunker(), embedder=embedder, repository=repo,
                            cleaners=[lambda a: None if a.url == "u4" else a])
            try:
                result = getattr(pipeline, method)(*args, on_progress=lambda p, s=None: progress.append((p, s)))
            except Exception as exc:
                result = (type(exc), str(exc))
            if is_dataclass(result):
                result = asdict(result)   # 모듈·노트북의 IngestResult는 다른 클래스라 값으로 비교
            outputs.append((result, progress, embedder.calls, repo.added, source.calls))
        return outputs

    def test_run_same_as_notebook(self):
        for kwargs in ({}, {"reused": ["r1", "r2"]}):
            with self.subTest(kwargs=kwargs), mock.patch("traceback.print_exc"):
                mod, ref = self.run_both("run", "질문", "qid", **kwargs)
                self.assertEqual(mod, ref)
        self.assertEqual(mod[0]["failed"], ["u2: 청킹 오류", "u3: 청크가 생성되지 않았습니다. (본문이 비었거나 문장 분리 결과가 없음)"])
        self.assertEqual(mod[3], [(["u1_0"], "벡터", ["u1"])])

    def test_run_errors_same_as_notebook(self):
        for kwargs in ({"queries": []}, {"fail": RuntimeError("네이버 오류")}):
            with self.subTest(kwargs=kwargs), mock.patch("traceback.print_exc"):
                mod, ref = self.run_both("run", "질문", "qid", **kwargs)
                self.assertEqual(mod, ref)
                self.assertIsInstance(mod[0], tuple)

    def test_ingest_same_as_notebook(self):
        mod, ref = self.run_both("ingest", [Article(url="known", body="x"), Article(url="u3", body="")])
        self.assertEqual(mod, ref)
        self.assertEqual(mod[2], [])   # 새 청크가 없으면 임베딩하지 않음


class FakeSearcher:
    def __init__(self, hits):
        self.hits = hits
        self.calls = []

    def search(self, query, article_ids=None, top_k=4, min_score=0.2):
        self.calls.append({"query": query, "article_ids": article_ids, "top_k": top_k, "min_score": min_score})
        return list(self.hits)


class FakeGenerator:
    def __init__(self, insufficient=False):
        self.insufficient = insufficient
        self.calls = []

    def create_response(self, question, retrieved):
        self.calls.append(("rag", question, len(retrieved)))
        return {"question": question, "answer": "답", "insufficient_evidence": self.insufficient}

    def create_plain_response(self, question):
        self.calls.append(("plain", question))
        return {"answer": "일반"}


class FakePipeline:
    def __init__(self):
        self.calls = []

    def run(self, text, qid, on_progress=None):
        self.calls.append((text, qid))
        on_progress(10, "수집 중")
        on_progress(45, None)
        return {"qid": qid, "found": 1}


def cell23_namespace(pipeline, searcher, generator, jobs):
    """cell 23의 _collect_evidence·_answer_question만 꺼내 실행한다 (서버 코드는 실행하지 않음)."""
    c23 = notebook.cell_source("# cell 23.")
    wanted = {"ASK_CONFIG", "_set", "_collect_evidence", "_answer_question"}
    nodes = [n for n in ast.parse(c23).body
             if (isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) and n.targets[0].id in wanted)
             or (isinstance(n, ast.FunctionDef) and n.name in wanted)]
    ns = {"jobs": jobs, "query_cache": {}, "pipeline": pipeline, "vector_search_manager": searcher,
          "_get_generator": lambda: generator}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<notebook cell 23>", "exec"), ns)
    return ns


@unittest.skipUnless(notebook.available(), "원본 노트북 없음")
class AnswerParityTest(unittest.TestCase):
    def test_answer_same_as_notebook_including_cache(self):
        hits = [{"chunk_id": "c1"}]
        # 노트북
        nb_pipe, nb_search, nb_gen, jobs = FakePipeline(), FakeSearcher(hits), FakeGenerator(), {"j": {}}
        nb = cell23_namespace(nb_pipe, nb_search, nb_gen, jobs)
        history = []
        jobs["j"] = type("Recorder", (dict,), {"update": lambda self, kw: (history.append(dict(kw)), dict.update(self, kw))})()
        nb_outputs = [nb["_answer_question"]("j", "  같은  질문 ", True), nb["_answer_question"]("j", "같은 질문", False)]
        # 모듈
        pipe, search, gen = FakePipeline(), FakeSearcher(hits), FakeGenerator()
        judge = mock.Mock()
        judge.judge.return_value = {"verdict": "TRUE"}
        service = AnswerService(pipe, search, gen, judge, AskConfig())
        progress = []
        record = lambda p, s=None: progress.append({"percent": p, **({"stage": s} if s else {})})
        results = [service.answer("  같은  질문 ", True, record), service.answer("같은 질문", False, record)]

        for result, (rag, retrieved, plain, info) in zip(results, nb_outputs):
            self.assertEqual((result.rag, result.retrieved, result.plain, result.info), (rag, retrieved, plain, info))
        self.assertEqual((pipe.calls, search.calls, gen.calls), (nb_pipe.calls, nb_search.calls, nb_gen.calls))
        self.assertEqual(len(pipe.calls), 1)   # 두 번째는 캐시
        # 진행률: 모듈은 노트북 _run_job의 시작(2%)·판정(98%) 표시도 맡는다. 그 둘을 빼면 노트북과 같다.
        self.assertEqual([p for p in progress if p["percent"] not in (2, 98)], history)

    def test_judge_gets_insufficient_flag(self):
        for insufficient in (True, False):
            judge = mock.Mock()
            service = AnswerService(FakePipeline(), FakeSearcher([]), FakeGenerator(insufficient), judge)
            result = service.answer("q")
            judge.judge.assert_called_once_with("q", result.rag, insufficient)
            self.assertIs(result.verdict, judge.judge.return_value)
            self.assertIsNone(result.plain)
            self.assertGreaterEqual(result.elapsed_ms, 0)

    def test_search_uses_ask_config(self):
        search = FakeSearcher([])
        AnswerService(FakePipeline(), search, FakeGenerator(), mock.Mock(), AskConfig(related_top_k=7, related_min_score=0.5)).answer("q")
        self.assertEqual(search.calls[0], {"query": "q", "article_ids": None, "top_k": 7, "min_score": 0.5})


if __name__ == "__main__":
    unittest.main()
