from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional
import traceback
from preprocessing import collect_articles
from storage import VectorStoreManager, VectorLoadManager

# CELL 21. 파이프라인 구간
# ═══════════════ 근거 수집 파이프라인 (전처리 → 청킹 → 임베딩 → 벡터 DB) ═══════════════
# 실행 순서: CELL 11(ArticleChunker) → 12(ChunkEmbedder) → 13(VectorStoreManager)
#            → 14(VectorLoadManager) → 이 셀 → UI 셀
# 이 셀은 청킹·임베딩·저장 클래스를 "재정의하지 않고" 위 셀의 클래스를 그대로 조립합니다.
#
# 이 셀의 전체 구조
#   0) 수집·전처리: CollectResult, KeywordExtractor, ArticleSource/NaverNewsSource, apply_cleaners
#   1) 벡터 저장소: VectorRepository (저장·복원·기사 ID 조회)
#   2) 전체 파이프라인: EvidencePipeline (ingest = 청킹→임베딩→저장, run = 질문부터 끝까지)
#
# ※ Callable, Optional, dataclass, field, ABC, abstractmethod, Path, traceback 등은
#   앞 셀에서 import 되어 있다고 가정합니다.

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
        if gen is None and "_get_generator" in globals():
            gen = globals()["_get_generator"]()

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
    """누적 vector_store를 메모리에 들고 있고, 저장은 VectorStoreManager에 맡긴다.

    - 시작할 때 Drive에 저장본이 있으면 VectorLoadManager로 복원한다.
    - add()는 이번에 새로 만든 (vector_store, embeddings)를 save()에 넘기고,
      반환된 '누적 vector_store'로 내부 상태를 교체한다.
    """

    def __init__(self, save_dir):
        self._manager = VectorStoreManager(save_dir)       # 저장 담당
        self.store = None                                  # 누적 벡터 DB (index, chunks 등을 담은 dict)
        # FAISS 인덱스 파일이 이미 있으면 이어서 쓰기 위해 복원
        if (Path(save_dir) / "article_vector.index").is_file():
            self.store = VectorLoadManager(save_dir).load()

    def known_article_ids(self):
        """DB에 저장된 모든 기사 ID 집합. DB가 비어 있으면 빈 집합."""
        return {c["article_id"] for c in self.store["chunks"]} if self.store else set()

    def add(self, new_store, embeddings):
        """새 청크·임베딩을 저장하고, 기존 저장분과 합쳐진 누적 store로 교체한다."""
        self.store = self._manager.save(new_store, embeddings)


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
    def ingest(self, articles, on_progress: ProgressFn = _noop) -> IngestResult:
        res = IngestResult()

        # 같은 실행 안에서 article_id가 겹치는 기사와 이미 저장된 기사는 제외
        # (VectorStoreManager.save는 저장본과의 중복만 거르므로 배치 내부 중복은 여기서 처리)
        seen = self.repository.known_article_ids()      # 이미 저장된 ID로 시작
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
        self.repository.add(new_store, embeddings)  # 누적 DB에 추가 저장
        return res

    def run(self, text, qid, on_progress: ProgressFn = _noop) -> dict:
        """질문 하나에 대해 LLM 검색어 생성부터 DB 저장까지 전부 실행하고, 이 질문의 근거 정보를 dict로 반환."""
        on_progress(10, "LLM 검색어 생성 및 뉴스 검색·관련 기사 수집 중")
        try:
            # 이미 DB에 있는 기사 ID를 넘겨 중복 수집을 피함
            got = self.source.collect(text, self.repository.known_article_ids())
        except Exception as exc:
            traceback.print_exc()
            raise RuntimeError(f"기사 수집 실패: {exc}") from exc   # 원인 예외를 연결해서 다시 던짐

        if not got.question.get("queries"):
            raise ValueError("입력 문장에서 검색어를 생성하지 못했습니다. 조금 더 구체적으로 입력해 주세요.")

        fresh = apply_cleaners(got.articles, self.cleaners)   # 추가 정제(없으면 그대로)
        res = self.ingest(fresh, on_progress)                 # 청킹 → 임베딩 → 저장

        # 질문-기사 연결: 청크를 수정하지 않고 article_id 목록으로 돌려준다.
        # (검색 시 이 article_id로 필터링하면 '이 질문의 근거'만 볼 수 있다)
        # 수집된 기사 중 실제로 DB에 들어 있는 것만 이 질문의 근거로 연결한다.
        # (이미 저장돼 ingest에서 건너뛴 기사도 포함, 청킹 실패 기사는 제외)
        stored = self.repository.known_article_ids()          # 저장 후 DB에 있는 모든 기사 ID
        # (재사용 기사 ∪ 이번에 수집한 기사) ∩ DB에 실제 저장된 기사 = 이 질문의 근거 기사
        article_ids = sorted(
            (set(got.reused_article_ids) | {a.url for a in fresh}) & stored)

        return {
            "qid": qid,
            "keywords": got.question["keywords"], "queries": got.question["queries"],
            "found": len(fresh) + len(got.reused_article_ids), "new_articles": len(res.used),   # 수집 건수 / 새로 저장된 건수
            "failed": res.failed,                       # 청킹에 실패한 기사와 사유
            "article_ids": article_ids,                 # 이 질문에 연결된 기사 ID
            "_used_articles": res.used,                 # 전역 상태 반영용(호출부에서 꺼내 쓰고 지움)
        }


# ───────────── 조립 예시 ─────────────
# chunker  = ArticleChunker(model, ChunkConfig(chunk_tokens=CHUNK_TOKENS, overlap_tokens=OVERLAP_TOKENS,
#                                              split_strategy=SPLIT_STRATEGY))
# embedder = ChunkEmbedder(model, model_name="BAAI/bge-m3", batch_size=16)
# repo     = VectorRepository(SAVE_DIR)
# pipeline = EvidencePipeline(
#     keyword_extractor=KeywordExtractor(analyzer, MAX_KEYWORDS),
#     source=NaverNewsSource(naver_config),
#     chunker=chunker, embedder=embedder, repository=repo)
# result = pipeline.run(text, qid, on_progress=...)
# vector_store = repo.store        # 검색에는 항상 repo.store를 사용
