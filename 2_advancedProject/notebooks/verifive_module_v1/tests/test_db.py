"""데이터 접근 계층(db) 시험. 가짜 DB로 SQL 순서·인자·결과 변환을 확인한다."""
import json
import unittest
from datetime import datetime, timezone
from unittest import mock

import numpy as np

from tests.fakes import FakeDatabase
from verifive.db import ConfigRegistry, PostgresArticleStore, QuestionLog
from verifive.domain import Article
from verifive.settings import ChunkConfig, EmbeddingConfig, ModelProfile

PROFILE = ModelProfile(model_name="BAAI/bge-m3", weight_dtype="float16", tokenizer_name="BAAI/bge-m3",
                       max_tokens=8192, dimension=1024)

# Neon test 브랜치의 실제 설정 행 (2026-12-15 조회). 모듈이 만드는 JSON이 이것과 같아야 기존 행을 찾는다.
DB_CHUNK_CONFIG_4 = {"batch_size": 8, "max_tokens": 500, "buffer_size": 1,
                     "input_template": "기사제목: {title}\n본문내용: {text}", "overlap_tokens": 50,
                     "reserve_tokens": 2, "semantic_model": "BAAI/bge-m3", "split_strategy": "paragraph",
                     "tokenizer_name": "BAAI/bge-m3", "semantic_model_dtype": "float16",
                     "breakpoint_percentile": 95}
DB_EMBEDDING_MODEL_3 = {"batch_size": 16, "max_tokens": 8192, "weight_dtype": "float16",
                        "input_template": "기사제목: {title}\n본문내용: {text}", "embedding_dtype": "float32"}


def make_registry(db, dev_db=None, chunk=ChunkConfig(), embed=EmbeddingConfig()):
    return ConfigRegistry(db, chunk, embed, PROFILE, dev_database=dev_db)


class ConfigRegistryTest(unittest.TestCase):
    def test_parameters_match_existing_db_rows(self):
        db = FakeDatabase(results=[(4,), (3,)])
        make_registry(db).check()
        (chunk_sql, chunk_params), (embed_sql, embed_params) = db.cursor.executed
        self.assertIn("FROM config.chunking_configs", chunk_sql)
        self.assertEqual(chunk_params[0], "hybrid_semantic")
        self.assertEqual(json.loads(chunk_params[1]), DB_CHUNK_CONFIG_4)
        self.assertIn("FROM config.embedding_models", embed_sql)
        self.assertEqual(embed_params[:2], ("BAAI/bge-m3", 1024))
        self.assertEqual(json.loads(embed_params[2]), DB_EMBEDDING_MODEL_3)

    def test_check_sets_ids(self):
        registry = make_registry(FakeDatabase(results=[(4,), (3,)]))
        self.assertEqual(registry.check(), (4, 3))
        self.assertEqual(registry.ids(), (4, 3))

    def test_ids_before_check_raises(self):
        with self.assertRaises(ValueError):
            make_registry(FakeDatabase()).ids()

    def test_check_missing_row_raises_and_keeps_ids_empty(self):
        registry = make_registry(FakeDatabase(results=[None, (3,)]))
        with self.assertRaisesRegex(ValueError, "청킹 설정"):
            registry.check()
        with self.assertRaises(ValueError):
            registry.ids()

    def test_template_mismatch_raises(self):
        with self.assertRaisesRegex(ValueError, "input_template"):
            make_registry(FakeDatabase(), embed=EmbeddingConfig(input_template="{title} {text}"))

    def test_register_inserts_only_missing_with_dev_account(self):
        db, dev = FakeDatabase(), FakeDatabase(results=[None, (6,), (3,)])
        registry = make_registry(db, dev_db=dev)
        self.assertEqual(registry.register(), (6, 3))
        sqls = dev.sqls()
        self.assertEqual(len(sqls), 3)
        self.assertIn("INSERT INTO config.chunking_configs", sqls[1])
        self.assertNotIn("INSERT", sqls[2])
        self.assertEqual(db.connect_count, 0)
        self.assertEqual(registry.ids(), (6, 3))

    def test_register_without_dev_account_raises(self):
        with self.assertRaises(ValueError):
            make_registry(FakeDatabase()).register()


def chunk(url, index, text="본문", tokens=3, emb_tokens=10):
    return {"chunk_id": f"{url}_chunk{index:04d}", "article_id": url, "chunk_index": index,
            "text": text, "token_count": tokens, "embedding_token_count": emb_tokens,
            "metadata": {"title": "제목", "url": url}}


class ReadyRegistry:
    def ids(self):
        return 4, 3


class ArticleStoreAddTest(unittest.TestCase):
    URL = "https://n.news.naver.com/article/1/2"

    def make_inputs(self):
        chunks = [chunk(self.URL, 0, "가"), chunk(self.URL, 1, "나")]
        art = Article(url=self.URL, title="제목", press="언론", published_at="2026-12-01T09:00:00", body="가 나")
        return {"dimension": 2, "chunks": chunks}, np.ones((2, 2), dtype="float32"), [art]

    def test_add_without_config_ids_raises(self):
        store = PostgresArticleStore(FakeDatabase(), make_registry(FakeDatabase()))
        with self.assertRaises(ValueError):
            store.add(*self.make_inputs())

    def test_add_shape_mismatch_raises(self):
        store = PostgresArticleStore(FakeDatabase(), ReadyRegistry())
        vector_store, _, articles = self.make_inputs()
        with self.assertRaises(ValueError):
            store.add(vector_store, np.ones((1, 2), dtype="float32"), articles)

    def test_add_saves_article_chunks_embeddings(self):
        db = FakeDatabase(results=[
            None,                       # INSERT article
            (11, "가 나"),               # SELECT article_id, cleaned_text
            (0, 0),                     # 저장 완료 여부
            None, ("c0", "가", 3),       # chunk 0
            None, ("c1", "나", 3),       # chunk 1
        ])
        store = PostgresArticleStore(db, ReadyRegistry())
        store.add(*self.make_inputs())
        sql, params = db.cursor.executed[0]
        self.assertIn("INSERT INTO news.articles", sql)
        self.assertEqual(params[3], datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc))   # KST 09:00
        self.assertEqual(db.cursor.executed[2][1], (3, 11, 4))   # (model_id, article_id, config_id)
        embed_sql, rows = db.cursor.executed[-1]
        self.assertIn("INSERT INTO news.embeddings", embed_sql)
        self.assertEqual([(r[0], r[1], r[2], r[4]) for r in rows], [("c0", 3, 2, 10), ("c1", 3, 2, 10)])

    def test_add_skips_fully_saved_article(self):
        db = FakeDatabase(results=[None, (11, "가 나"), (2, 2)])
        PostgresArticleStore(db, ReadyRegistry()).add(*self.make_inputs())
        self.assertEqual(len(db.cursor.executed), 3)

    def test_add_body_mismatch_raises(self):
        db = FakeDatabase(results=[None, (11, "다른 본문"), (0, 0)])
        with self.assertRaisesRegex(ValueError, "정제 본문"):
            PostgresArticleStore(db, ReadyRegistry()).add(*self.make_inputs())


class ArticleStoreReadTest(unittest.TestCase):
    def test_load_all(self):
        published = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
        db = FakeDatabase(results=[[("uuid-1", "u1", 0, "본문", 3, 10, "제목", "언론", published)]])
        store = PostgresArticleStore(db, ReadyRegistry())
        result = store.load()
        sql, params = db.cursor.executed[0]
        self.assertNotIn("WHERE", sql)
        self.assertEqual(params, [])
        self.assertEqual(result["chunk_ids"], ["uuid-1"])
        self.assertEqual(result["chunks"][0], {
            "chunk_id": "uuid-1", "article_id": "u1", "chunk_index": 0, "text": "본문",
            "token_count": 3, "embedding_token_count": 10,
            "metadata": {"title": "제목", "url": "u1", "press": "언론", "published_at": "2026-12-01 09:00:00"}})

    def test_load_filtered(self):
        db = FakeDatabase(results=[[]])
        PostgresArticleStore(db, ReadyRegistry()).load(["u1"])
        sql, params = db.cursor.executed[0]
        self.assertIn("WHERE a.url = ANY(%s)", sql)
        self.assertEqual(params, [["u1"]])

    def test_known_article_ids(self):
        db = FakeDatabase(results=[[("u1",), ("u2",)]])
        self.assertEqual(PostgresArticleStore(db, ReadyRegistry()).known_article_ids(), {"u1", "u2"})


class QuestionLogTest(unittest.TestCase):
    def test_record_inserts_question(self):
        db = FakeDatabase()
        self.assertTrue(QuestionLog(db).record("질문"))
        self.assertEqual(db.cursor.executed[0][1], ("질문",))
        self.assertIn("INSERT INTO evaluation.questions", db.cursor.executed[0][0])

    def test_record_failure_does_not_raise(self):
        db = FakeDatabase(fail=RuntimeError("권한 없음"))
        with mock.patch("builtins.print") as printed:
            self.assertFalse(QuestionLog(db).record("질문"))
        printed.assert_called_once()


if __name__ == "__main__":
    unittest.main()
