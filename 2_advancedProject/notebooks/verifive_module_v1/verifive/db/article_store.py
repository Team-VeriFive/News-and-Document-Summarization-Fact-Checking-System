"""기사·청크·임베딩 저장소. 노트북의 VectorStoreManager(CELL 13), VectorLoadManager(CELL 14),
VectorRepository.known_article_ids()(CELL 21)를 하나로 합쳤다.
"""
from __future__ import annotations

from ..interfaces import ArticleStore
from ._time import format_published_at, parse_published_at

_KNOWN_ARTICLES = """
    SELECT a.url
    FROM news.articles a
    JOIN news.chunks c ON c.article_id = a.article_id
    LEFT JOIN news.embeddings e ON e.chunk_id = c.chunk_id
    GROUP BY a.url
    HAVING COUNT(*) = COUNT(e.embedding_id)
"""
_INSERT_ARTICLE = """
    INSERT INTO news.articles (url, title, press, published_at, cleaned_text)
    VALUES (%s, %s, %s, %s, %s)
    ON CONFLICT (url) DO NOTHING
"""
_SELECT_ARTICLE = "SELECT article_id, cleaned_text FROM news.articles WHERE url = %s"
_SAVED_STATUS = """
    SELECT COUNT(*), COUNT(e.embedding_id)
    FROM news.chunks c
    LEFT JOIN news.embeddings e ON e.chunk_id = c.chunk_id AND e.model_id = %s
    WHERE c.article_id = %s AND c.config_id = %s
"""
_INSERT_CHUNK = """
    INSERT INTO news.chunks (article_id, config_id, chunk_index, chunk_text, token_count)
    VALUES (%s, %s, %s, %s, %s)
    ON CONFLICT (article_id, config_id, chunk_index) DO NOTHING
"""
_SELECT_CHUNK = """
    SELECT chunk_id, chunk_text, token_count FROM news.chunks
    WHERE article_id = %s AND config_id = %s AND chunk_index = %s
"""
_INSERT_EMBEDDINGS = """
    INSERT INTO news.embeddings (chunk_id, model_id, dimension, embedding, embedding_token_count)
    VALUES (%s, %s, %s, %s, %s)
    ON CONFLICT (chunk_id, model_id) DO NOTHING
"""
_LOAD_CHUNKS = """
    SELECT c.chunk_id, a.url, c.chunk_index, c.chunk_text,
           c.token_count, e.embedding_token_count, a.title, a.press, a.published_at
    FROM news.embeddings e
    JOIN news.chunks c ON c.chunk_id = e.chunk_id
    JOIN news.articles a ON a.article_id = c.article_id
"""


class PostgresArticleStore(ArticleStore):
    """Neon(news 스키마)에 기사·청크·임베딩을 저장하고 읽는다.

    database: DatabaseConnectionManager (서비스 계정)
    config_registry: 설정 ID를 주는 객체 (ids() -> (config_id, model_id))
    """

    def __init__(self, database, config_registry):
        self.__database = database
        self.__config_registry = config_registry

    def known_article_ids(self):
        """청크·임베딩까지 저장이 끝난 기사 URL 집합 (설정 조건 없음)."""
        with self.__database.connect() as conn, conn.cursor() as cur:
            cur.execute(_KNOWN_ARTICLES)
            return {row[0] for row in cur.fetchall()}

    def add(self, vector_store, embeddings, articles):
        """신규 기사 → 청크 → 임베딩을 한 트랜잭션으로 저장한다.

        - 같은 URL의 기사는 덮어쓰지 않는다. 정제 본문만 저장한다 (raw_body는 저장하지 않음).
        - 현재 설정으로 저장이 끝난 기사는 건너뛴다.
        - DB가 만든 기사·청크 ID를 FK 연결에 쓴다.
        """
        chunks = vector_store["chunks"]
        if embeddings.shape != (len(chunks), vector_store["dimension"]):
            raise ValueError("청크 수·벡터 수·차원이 일치해야 합니다.")
        config_id, model_id = self.__config_registry.ids()

        article_map = {art.url: art for art in articles}
        grouped = {}
        for chunk, vector in zip(chunks, embeddings):
            grouped.setdefault(chunk["article_id"], []).append((chunk, vector))

        with self.__database.connect() as conn, conn.cursor() as cur:
            for url, group in grouped.items():
                self.__save_article(cur, article_map[url], group, config_id, model_id)

    def load(self, article_ids=None):
        """저장된 청크와 메타데이터를 읽는다 (벡터는 읽지 않음). None이면 전체, 빈 목록이면 빈 결과."""
        sql, params = _LOAD_CHUNKS, []
        if article_ids is not None:
            sql += " WHERE a.url = ANY(%s)"
            params.append(list(article_ids))
        sql += " ORDER BY a.url, c.chunk_index"

        with self.__database.connect() as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()

        chunks = []
        for chunk_id, url, number, text, tokens, embedding_tokens, title, press, published_at in rows:
            metadata = {"title": title, "url": url, "press": press,
                        "published_at": format_published_at(published_at)}
            # 청크 ID는 DB UUID, 기사 필터용 article_id는 URL
            chunks.append({"chunk_id": str(chunk_id), "article_id": url, "chunk_index": number,
                           "text": text, "token_count": tokens, "embedding_token_count": embedding_tokens,
                           "metadata": metadata})
        return {"chunks": chunks, "chunk_ids": [c["chunk_id"] for c in chunks]}

    @staticmethod
    def __save_article(cur, art, group, config_id, model_id):
        """기사 한 건과 그 청크·임베딩을 저장한다."""
        cur.execute(_INSERT_ARTICLE, (art.url, art.title, art.press,
                                      parse_published_at(art.published_at), art.body))
        cur.execute(_SELECT_ARTICLE, (art.url,))
        article_id, saved_body = cur.fetchone()

        # 현재 청킹·임베딩 설정으로 저장이 끝났는지만 확인한다.
        cur.execute(_SAVED_STATUS, (model_id, article_id, config_id))
        total, embedded = cur.fetchone()
        if total and total == embedded:
            return
        # 같은 URL의 기존 정제 본문과 다른 내용으로 청크를 연결하면 안 된다.
        if saved_body != art.body:
            raise ValueError(f"기존 정제 본문과 일치하지 않습니다: {art.url}")

        embedding_rows = []
        for chunk, vector in group:
            cur.execute(_INSERT_CHUNK, (article_id, config_id, chunk["chunk_index"],
                                        chunk["text"], chunk["token_count"]))
            cur.execute(_SELECT_CHUNK, (article_id, config_id, chunk["chunk_index"]))
            chunk_id, saved_text, saved_tokens = cur.fetchone()
            if (saved_text, saved_tokens) != (chunk["text"], chunk["token_count"]):
                raise ValueError(f"기존 청크와 일치하지 않습니다: {art.url}")
            # pgvector 어댑터로 원래 임베딩 배열을 저장한다. 재임베딩하지 않는다.
            embedding_rows.append((chunk_id, model_id, len(vector), vector, chunk["embedding_token_count"]))

        cur.executemany(_INSERT_EMBEDDINGS, embedding_rows)
