"""공통 계층(settings, domain, interfaces) 시험."""
import os
import unittest
from dataclasses import FrozenInstanceError, asdict
from unittest import mock

from verifive import domain, interfaces, settings


class DatabaseSettingsTest(unittest.TestCase):
    ENV = {"DB_HOST": "h", "DB_NAME": "n", "DB_SERVICE_USER": "svc", "DB_SERVICE_PASSWORD": "secret",
           "DB_USER": "dev", "DB_PASSWORD": "devsecret"}

    def test_from_env_service_account(self):
        with mock.patch.dict(os.environ, self.ENV, clear=True):
            db = settings.DatabaseSettings.from_env()
        self.assertEqual((db.host, db.dbname, db.user, db.password), ("h", "n", "svc", "secret"))

    def test_from_env_developer_account(self):
        with mock.patch.dict(os.environ, self.ENV, clear=True):
            db = settings.DatabaseSettings.from_env("DB_USER", "DB_PASSWORD")
        self.assertEqual((db.user, db.password), ("dev", "devsecret"))

    def test_from_env_missing_value_raises(self):
        with mock.patch.dict(os.environ, {"DB_HOST": "h"}, clear=True):
            with self.assertRaises(ValueError):
                settings.DatabaseSettings.from_env()

    def test_password_hidden_in_repr(self):
        db = settings.DatabaseSettings("h", "n", "u", "secret")
        self.assertNotIn("secret", repr(db))


class ConfigDefaultsTest(unittest.TestCase):
    """기본값이 노트북과 같아야 DB의 기존 설정 행(config 4, model 3)과 맞는다."""

    def test_chunk_config_matches_notebook(self):
        self.assertEqual(asdict(settings.ChunkConfig()), {
            "algorithm": "hybrid_semantic", "max_tokens": 500, "overlap_tokens": 50,
            "reserve_tokens": 2, "split_strategy": "paragraph", "breakpoint_percentile": 95,
            "buffer_size": 1, "batch_size": 8, "input_template": "기사제목: {title}\n본문내용: {text}",
        })

    def test_embedding_config_matches_notebook(self):
        self.assertEqual(asdict(settings.EmbeddingConfig()), {
            "batch_size": 16, "embedding_dtype": "float32",
            "input_template": "기사제목: {title}\n본문내용: {text}",
        })

    def test_related_news_config_matches_notebook(self):
        self.assertEqual(asdict(settings.RelatedNewsConfig()), {
            "max_keywords": 6, "max_queries": 3, "results_per_query": 7,
            "max_articles_per_question": 3, "max_fetch_per_question": 6,
            "timeout": 10, "attempts": 3, "request_interval": 0.1,
        })

    def test_generation_config_matches_notebook(self):
        cfg = settings.GenerationConfig()
        self.assertEqual(cfg.model_name, "Qwen/Qwen2.5-14B-Instruct-AWQ")
        self.assertEqual(cfg.revision, "539535859b135b0244c91f3e59816150c8056698")
        self.assertEqual((cfg.max_model_len, cfg.max_new_tokens), (8192, 512))
        self.assertEqual(cfg.citable_source_types, ("related",))
        self.assertEqual(cfg.gpu_memory_utilization, 0.65)

    def test_ask_config_matches_notebook(self):
        self.assertEqual(asdict(settings.AskConfig()), {
            "related_top_k": 4, "related_min_score": 0.2,
            "snippet_chars": 220, "max_question_chars": 2000,
        })

    def test_configs_are_immutable(self):
        with self.assertRaises(FrozenInstanceError):
            settings.ChunkConfig().max_tokens = 1
        with self.assertRaises(FrozenInstanceError):
            settings.ModelProfile("m", "float16", "t", 8192, 1024).dimension = 1


class DomainTest(unittest.TestCase):
    def test_article_defaults(self):
        art = domain.Article(url="u")
        self.assertEqual((art.raw_body, art.body, art.doc_type, art.clean_log, art.warnings),
                         ("", "", "news", [], []))

    def test_article_lists_not_shared(self):
        a, b = domain.Article(), domain.Article()
        a.warnings.append("x")
        self.assertEqual(b.warnings, [])

    def test_article_key_uses_url(self):
        self.assertEqual(domain.article_key(domain.Article(url="https://n.news.naver.com/article/1/2")),
                         "https://n.news.naver.com/article/1/2")

    def test_result_defaults(self):
        self.assertEqual(domain.CollectResult(question={}).reused_article_ids, set())
        res = domain.IngestResult()
        self.assertEqual((res.used, res.failed, res.new_chunks), ([], [], []))


class InterfacesTest(unittest.TestCase):
    def test_interfaces_are_abstract(self):
        for cls in (interfaces.ArticleSource, interfaces.ArticleStore, interfaces.Searcher,
                    interfaces.TextGenerator, interfaces.AnswerGenerator):
            with self.subTest(cls=cls.__name__):
                with self.assertRaises(TypeError):
                    cls()

    def test_searcher_subclass_works(self):
        class Fake(interfaces.Searcher):
            def search(self, query, article_ids=None, top_k=4):
                return [{"chunk_id": "c1"}][:top_k]
        self.assertEqual(Fake().search("q"), [{"chunk_id": "c1"}])


if __name__ == "__main__":
    unittest.main()
