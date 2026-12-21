# CELL 21. 파이프라인 구간
# ═══════════════ 근거 수집 파이프라인 (전처리 → 청킹 → 임베딩 → 벡터 DB) ═══════════════
# 실행 순서: CELL 11(ArticleChunker) → 12(ChunkEmbedder) → 13(VectorStoreManager)
#            → 14(VectorLoadManager) → 이 셀 → UI 셀
# 이 셀은 청킹·임베딩·저장 클래스를 "재정의하지 않고" 위 셀의 클래스를 그대로 조립합니다.
#
# 이 셀의 전체 구조
#   0) 수집·전처리: CollectResult, ArticleSource/NaverNewsSource, apply_cleaners
#   1) 벡터 저장소: VectorRepository (저장·복원·기사 ID 조회)
#   2) 전체 파이프라인: EvidencePipeline (ingest = 청킹→임베딩→저장, run = 질문부터 끝까지)

import traceback
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Callable, Optional

from ..collect import collect_articles
from ..database import DATABASE
from ..rag import _get_generator
from ..storage import VectorStoreManager

# 진행률 콜백의 타입: (퍼센트, 단계 설명 또는 None) -> 반환값 없음
ProgressFn = Callable[[int, Optional[str]], None]


def _noop(percent: int, stage: Optional[str] = None) -> None:
    """진행률 콜백을 넘기지 않았을 때 쓰는 기본 함수. 아무것도 하지 않는다."""
    pass


# ───────────── 0) 수집·전처리 ─────────────
@dataclass
class CollectResult:
    """어떤 수집원을 쓰든 파이프라인이 받는 공통 결과 형식."""
    question: dict                                          # {"keywords": [...], "queries": [...]}
    articles: list = field(default_factory=list)            # 이번에 새로 수집한 기사
    reused_article_ids: set = field(default_factory=set)    # 이미 DB에 있어 연결만 할 기사


def article_key(art):
    """Article에는 article_id가 없으므로 정규화된 URL을 ID로 사용"""
    # article_id 속성이 있으면 그것을, 없으면(None) URL을 기사 식별자로 사용
    return getattr(art, "article_id", None) or art.url


class ArticleSource(ABC):
    """기사 수집원 인터페이스. 다른 수집원을 붙일 때 collect()만 구현하면 된다."""

    @abstractmethod
    def collect(self, text, known_article_ids) -> CollectResult: ...


class NaverNewsSource(ArticleSource):
    """CELL 9의 collect_articles()를 그대로 호출하는 어댑터."""

    def __init__(self, generator=None):
        self.generator = generator

    def collect(self, text, known_article_ids):
        # 주입받은 generator가 없으면 전역 generator(_get_generator)를 찾아 사용
        gen = self.generator
        if gen is None:
            gen = _get_generator()

        # 이미 DB에 있는 URL은 넘겨서 중복 수집을 피하고, 결과를 공통 형식(CollectResult)으로 변환
        raw = collect_articles(text, known_urls=known_article_ids, generator=gen)
        return CollectResult(
            question=raw["question"],
            articles=raw["related_articles"],
            reused_article_ids=set(raw["reused_urls"]),
        )


# 추가 정제 단계: article -> article(수정본) 또는 None(버림)
ArticleCleaner = Callable[[object], Optional[object]]

def apply_cleaners(articles, cleaners):
    """기사마다 정제 함수들을 순서대로 적용한다. 하나라도 None을 반환하면 그 기사는 버린다."""
    out = []
    for art in articles:
        for clean in cleaners:
            art = clean(art)
            if art is None:      # 버려진 기사는 이후 정제 단계를 건너뜀
                break
        if art is not None:
            out.append(art)
    return out


# ───────────── 1) 벡터 저장소 (CELL 13·14 래퍼) ─────────────
class VectorRepository:
    """DB 저장·기사 URL 조회를 연결합니다.

    - 변경: 초기화 시 기존 벡터를 복원하지 않습니다.
    - add()는 이번에 생성한 청크·임베딩·정제 기사를 저장합니다.
    - 현재 수집분을 검색용 메모리 저장소로 유지하지 않습니다.
    """

    def __init__(self):
        self._manager = VectorStoreManager()  # 변경: Drive 경로 인자 제거

    def known_article_ids(self):
        """저장 완료된 기사 URL 집합(변경: 설정 조건 없음). 기존 수집부의 URL 비교 방식 유지."""
        # 변경: 메모리 청크 대신 DB에서 URL만 조회합니다. 벡터는 읽지 않습니다.
        with DATABASE.connect() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT a.url
                FROM news.articles a
                JOIN news.chunks c ON c.article_id = a.article_id
                LEFT JOIN news.embeddings e ON e.chunk_id = c.chunk_id
                GROUP BY a.url
                HAVING COUNT(*) = COUNT(e.embedding_id)
            """)
            return {row[0] for row in cur.fetchall()}

    def add(self, new_store, embeddings, articles):
        # 변경: 정제 기사 객체를 전달하여 pgvector 형식으로 저장합니다.
        self._manager.save(new_store, embeddings, articles)

# ───────────── 2) 전체 파이프라인 ─────────────
@dataclass
class IngestResult:
    """ingest() 한 번의 결과 요약."""
    used: list = field(default_factory=list)       # 청킹에 성공한 기사
    failed: list = field(default_factory=list)     # "url: 사유"
    new_chunks: list = field(default_factory=list) # 이번에 새로 만든 청크


class EvidencePipeline:
    """질문 → LLM 검색어 생성·기사 수집 → 추가 정제 → 청킹(CELL 11) → 임베딩(CELL 12) → 저장(CELL 13).

    각 단계는 생성자로 주입한다. UI는 run() 한 줄만 호출하면 된다.
    """

    def __init__(self, source, chunker, embedder, repository, cleaners=()):
        self.source = source                        # ArticleSource
        self.cleaners = list(cleaners)
        self.chunker = chunker                      # ArticleChunker (chunk(list) 사용)
        self.embedder = embedder                    # ChunkEmbedder (embed(chunks) 사용)
        self.repository = repository                # VectorRepository

    # 청킹→임베딩→저장만 따로 쓰고 싶을 때(예: 업로드 문서 색인)도 호출 가능
    def ingest(self, articles, on_progress: ProgressFn = _noop, known_article_ids=None) -> IngestResult:
        res = IngestResult()

        # 같은 실행 안에서 article_id가 겹치는 기사와 이미 저장된 기사는 제외
        # (VectorStoreManager.save는 저장본과의 중복만 거르므로 배치 내부 중복은 여기서 처리)
        # run()에서 받은 같은 질문의 조회 결과를 재사용해 DB 전체 URL 집계를 중복 실행하지 않습니다.
        seen = set(known_article_ids) if known_article_ids is not None else self.repository.known_article_ids()
        unique = []
        for art in articles:
            if article_key(art) in seen: continue       # 이미 있거나 배치 안에서 앞서 나온 기사는 건너뜀
            seen.add(article_key(art))                  # 이번 배치에서 본 기사로 기록
            unique.append(art)

        on_progress(40, f"본문 청킹 중 (기사 {len(unique)}건)")
        for n, art in enumerate(unique, 1):
            try:                                    # 기사 하나가 실패해도 나머지는 진행
                chunks = self.chunker.chunk([art])  # 의미 기반 청킹
                if not chunks:
                    raise ValueError("청크가 생성되지 않았습니다. (본문이 비었거나 문장 분리 결과가 없음)")
                res.new_chunks.extend(chunks)
                res.used.append(art)
            except Exception as exc:
                res.failed.append(f"{getattr(art, 'url', '?')}: {exc}")   # 실패 사유를 기록하고 계속
            on_progress(40 + int(10 * n / len(unique)), None)             # 청킹 구간은 진행률 40~50%

        if not res.new_chunks:                      # 새로 저장할 청크가 없으면 임베딩·저장 생략
            return res

        on_progress(50, f"임베딩 중 (청크 {len(res.new_chunks)}개)")
        embeddings, new_store = self.embedder.embed(res.new_chunks)   # 청크를 벡터로 변환

        on_progress(76, "벡터 DB에 저장 중")
        self.repository.add(new_store, embeddings, res.used)  # 변경: 정제 기사 객체도 전달하여 DB에 저장
        return res

    def run(self, text, qid, on_progress: ProgressFn = _noop) -> dict:
        """질문 하나에 대해 LLM 검색어 생성부터 DB 저장까지 전부 실행하고, 이 질문의 근거 정보를 dict로 반환."""
        on_progress(10, "LLM 검색어 생성 및 뉴스 검색·관련 기사 수집 중")
        # 같은 질문의 수집·저장에서 저장 기사 URL 집합을 한 번만 조회합니다.
        known_article_ids = self.repository.known_article_ids()
        try:
            # 이미 DB에 있는 기사 ID를 넘겨 중복 수집을 피함
            got = self.source.collect(text, known_article_ids)
        except Exception as exc:
            traceback.print_exc()
            raise RuntimeError(f"기사 수집 실패: {exc}") from exc   # 원인 예외를 연결해서 다시 던짐

        if not got.question.get("queries"):
            raise ValueError("입력 문장에서 검색어를 생성하지 못했습니다. 조금 더 구체적으로 입력해 주세요.")

        fresh = apply_cleaners(got.articles, self.cleaners)   # 추가 정제(없으면 그대로)
        res = self.ingest(fresh, on_progress, known_article_ids=known_article_ids)  # 청킹 → 임베딩 → 저장

        return {
            "qid": qid,
            "keywords": got.question["keywords"], "queries": got.question["queries"],
            "found": len(fresh) + len(got.reused_article_ids), "new_articles": len(res.used),   # 수집 건수 / 새로 저장된 건수
            "failed": res.failed,                       # 청킹에 실패한 기사와 사유
            # 추가: 이번 수집 결과 기사 ID(= URL) 전부 (새로 받은 기사 ∪ DB에 이미 있던 기사). 키워드 검색 대상
            "article_ids": sorted({a.url for a in got.articles} | set(got.reused_article_ids)),
        }
