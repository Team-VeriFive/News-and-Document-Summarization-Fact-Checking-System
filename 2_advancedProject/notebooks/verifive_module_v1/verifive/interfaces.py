"""계층 사이의 인터페이스(추상 클래스).

응용 계층(pipeline)은 이 인터페이스에만 의존하고, 실제 구현은 조립 파일(app.py)에서 넘겨받는다.
B안(포트와 어댑터)으로 옮길 때는 이 파일이 포트가 된다. (docs/아키텍처.md 4장, 10장)
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterable, Optional

from .domain import CollectResult, SearchHit


class ArticleSource(ABC):
    """기사 수집처. 다른 수집처를 붙일 때 collect()만 구현하면 된다. (구현: collect.NaverNewsSource)"""

    @abstractmethod
    def collect(self, text: str, known_article_ids: set[str]) -> CollectResult:
        """질문 text에 대한 근거 기사를 수집한다. known_article_ids에 있는 기사는 본문을 다시 받지 않는다."""


class ArticleStore(ABC):
    """기사·청크·임베딩 저장소. (구현: db.PostgresArticleStore)"""

    @abstractmethod
    def known_article_ids(self) -> set[str]:
        """청크·임베딩까지 저장이 끝난 기사 ID(URL) 집합."""

    @abstractmethod
    def add(self, vector_store: dict, embeddings, articles: list) -> None:
        """ChunkEmbedder.embed()의 결과(vector_store, embeddings)와 정제 기사 목록을 저장한다."""

    @abstractmethod
    def load(self, article_ids: Optional[Iterable[str]] = None) -> dict:
        """저장된 청크를 읽는다. None이면 전체. 반환: {"chunks": [...], "chunk_ids": [...]} (벡터는 읽지 않음)."""


class Searcher(ABC):
    """검색기. (구현: search.VectorSearchManager, KeywordSearchManager, HybridSearchManager)

    구현마다 기본값이 있는 추가 인자(min_score, 가중치 등)를 둘 수 있다.
    """

    @abstractmethod
    def search(self, query: str, article_ids: Optional[Iterable[str]] = None, top_k: int = 4) -> list[SearchHit]:
        """질문과 관련된 청크를 점수 높은 순으로 최대 top_k개 돌려준다. article_ids가 빈 목록이면 빈 결과."""


class TextGenerator(ABC):
    """LLM 텍스트 생성기. 검색어 생성·주장 판정이 쓴다. (구현: rag.RAGGenerator)"""

    @abstractmethod
    def generate(self, messages: list[dict]) -> tuple[str, dict]:
        """채팅 메시지 목록 → (답변 텍스트, 생성 측정값)."""


class AnswerGenerator(ABC):
    """근거 기반 답변 생성기. 응답 서비스가 쓴다. (구현: rag.RAGGenerator)"""

    @abstractmethod
    def create_response(self, question: str, retrieved_chunks: list[SearchHit]) -> dict:
        """검색 결과를 근거로 답변을 만든다. 근거가 없으면 모델을 호출하지 않고 '근거 부족'을 돌려준다."""

    @abstractmethod
    def create_plain_response(self, question: str) -> dict:
        """근거 없이 같은 모델로 답한다 (비교 기준선)."""
