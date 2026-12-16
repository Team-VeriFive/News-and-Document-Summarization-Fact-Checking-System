"""색인 계층(indexing) 시험. 같은 가짜 모델로 노트북 CELL 11·12와 결과가 같은지 비교한다."""
import json
import re
import unittest
from dataclasses import asdict, dataclass, field
from typing import ClassVar

import numpy as np

from tests import notebook
from tests.fakes import FakeEmbeddingModel
from verifive.domain import Article
from verifive.indexing import ArticleChunker, ChunkEmbedder, read_model_profile
from verifive.settings import ChunkConfig, EmbeddingConfig, ModelProfile

ARTICLES = [
    Article(url="https://n.news.naver.com/article/001/1", title="반도체 수출",
            body="반도체 수출이 늘었다. 3.5% 증가했다! 정부는 지원을 확대한다.\n\n"
                 "두 번째 문단입니다. 시장 반응은 엇갈렸다? 전문가들은 신중하다.\n\n"
                 "아주 긴 문장이 이어진다 그리고 끝없이 계속된다 마침표 없이 이어지는 내용이 여기에 있다",
            press="연합뉴스", published_at="2026-12-01 09:00:00", warnings=["경고"]),
    Article(url="https://n.news.naver.com/article/001/2", title=None, body="한 문장뿐입니다."),
    Article(url="https://n.news.naver.com/article/001/3", title="빈 기사", body="   "),
]

CONFIGS = [
    ChunkConfig(),
    ChunkConfig(split_strategy="sentence", overlap_tokens=5),
    ChunkConfig(max_tokens=30, buffer_size=2, breakpoint_percentile=50),
]


def notebook_namespace():
    ns = {"dataclass": dataclass, "field": field, "ClassVar": ClassVar, "re": re, "np": np,
          "asdict": asdict, "json": json}
    return notebook.run_cells(ns, "# CELL 11.", "# CELL 12.")


@unittest.skipUnless(notebook.available(), "원본 노트북 없음")
class ChunkerParityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nb = notebook_namespace()

    def test_chunks_same_as_notebook(self):
        for config in CONFIGS:
            nb_config = self.nb["ChunkConfig"](**asdict(config))
            with self.subTest(config=config):
                mod_chunks = ArticleChunker(FakeEmbeddingModel(), config).chunk(ARTICLES)
                nb_chunks = self.nb["ArticleChunker"](FakeEmbeddingModel(), nb_config).chunk(ARTICLES)
                self.assertEqual(mod_chunks, nb_chunks)
                self.assertTrue(mod_chunks)

    def test_chunks_respect_limit(self):
        config = ChunkConfig(max_tokens=30)
        for chunk in ArticleChunker(FakeEmbeddingModel(), config).chunk(ARTICLES):
            self.assertLessEqual(chunk["embedding_token_count"], 30)

    def test_embed_same_as_notebook(self):
        model = FakeEmbeddingModel()
        chunks = ArticleChunker(model, CONFIGS[2]).chunk(ARTICLES)
        self.nb["EmbeddingConfig"].read_model(model)
        nb_emb, nb_store = self.nb["ChunkEmbedder"](model, self.nb["EmbeddingConfig"]()).embed(chunks)
        mod_emb, mod_store = ChunkEmbedder(model).embed(chunks)
        np.testing.assert_array_equal(mod_emb, nb_emb)
        self.assertEqual(mod_emb.dtype, nb_emb.dtype)
        self.assertEqual(mod_store, nb_store)

    def test_empty_embed_same_as_notebook(self):
        model = FakeEmbeddingModel()
        nb_emb, nb_store = self.nb["ChunkEmbedder"](model, self.nb["EmbeddingConfig"]()).embed([])
        mod_emb, mod_store = ChunkEmbedder(model).embed([])
        self.assertEqual((mod_emb.shape, mod_emb.dtype), (nb_emb.shape, nb_emb.dtype))
        self.assertEqual(mod_store["chunks"], nb_store["chunks"])

    def test_model_profile_same_as_notebook_classvars(self):
        model = FakeEmbeddingModel()
        self.nb["ChunkConfig"].read_model(model)
        self.nb["EmbeddingConfig"].read_model(model)
        nb_chunk, nb_embed = self.nb["ChunkConfig"], self.nb["EmbeddingConfig"]
        profile = read_model_profile(model)
        self.assertEqual(profile, ModelProfile(
            model_name=nb_embed.MODEL_NAME, weight_dtype=nb_embed.WEIGHT_DTYPE,
            tokenizer_name=nb_chunk.TOKENIZER_NAME, max_tokens=nb_embed.MAX_TOKENS, dimension=nb_embed.DIMENSION))
        self.assertEqual((nb_chunk.SEMANTIC_MODEL, nb_chunk.SEMANTIC_MODEL_DTYPE),
                         (profile.model_name, profile.weight_dtype))


class EmbedderTest(unittest.TestCase):
    def test_uses_template_and_normalizes(self):
        model = FakeEmbeddingModel()
        chunks = [{"chunk_id": "c", "text": "본문", "metadata": {"title": "제목"}}]
        emb, store = ChunkEmbedder(model, EmbeddingConfig(batch_size=3)).embed(chunks)
        self.assertEqual(model.encode_calls[0], {"texts": ["기사제목: 제목\n본문내용: 본문"], "batch_size": 3})
        self.assertAlmostEqual(float(np.linalg.norm(emb[0])), 1.0, places=6)
        self.assertEqual(store["chunk_ids"], ["c"])
        self.assertEqual(store["embedding_model"], "fake/model")


if __name__ == "__main__":
    unittest.main()
