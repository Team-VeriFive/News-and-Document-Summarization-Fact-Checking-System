"""근거 수집 파이프라인. 노트북 CELL 21의 apply_cleaners, EvidencePipeline.

질문 → (수집처) LLM 검색어 생성·기사 수집 → 추가 정제 → 청킹 → 임베딩 → (저장소) 저장.
각 단계는 생성자로 주입하며, 이 파일은 구현 모듈을 import하지 않는다.
"""
from __future__ import annotations

import traceback

from ..domain import IngestResult, article_key, no_progress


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


class EvidencePipeline:
    """공개 인터페이스: ingest(articles, on_progress), run(text, qid, on_progress).

    source: ArticleSource (collect(text, known_article_ids))
    chunker: chunk(articles) -> 청크 목록 (indexing.ArticleChunker)
    embedder: embed(chunks) -> (embeddings, vector_store) (indexing.ChunkEmbedder)
    repository: ArticleStore (known_article_ids(), add())
    cleaners: 추가 정제 함수 목록 (article -> article 또는 None)
    """

    def __init__(self, source, chunker, embedder, repository, cleaners=()):
        self.__source = source
        self.__cleaners = list(cleaners)
        self.__chunker = chunker
        self.__embedder = embedder
        self.__repository = repository

    def ingest(self, articles, on_progress=no_progress) -> IngestResult:
        """청킹 → 임베딩 → 저장. 수집 없이 이 부분만 따로 쓸 수도 있다 (예: 업로드 문서 색인)."""
        res = IngestResult()

        # 같은 실행 안에서 ID가 겹치는 기사와 이미 저장된 기사는 제외
        # (저장소는 저장본과의 중복만 거르므로 배치 내부 중복은 여기서 처리)
        seen = self.__repository.known_article_ids()
        unique = []
        for art in articles:
            if article_key(art) in seen:
                continue
            seen.add(article_key(art))
            unique.append(art)

        on_progress(40, f"본문 청킹 중 (기사 {len(unique)}건)")
        for n, art in enumerate(unique, 1):
            try:                                    # 기사 하나가 실패해도 나머지는 진행
                chunks = self.__chunker.chunk([art])
                if not chunks:
                    raise ValueError("청크가 생성되지 않았습니다. (본문이 비었거나 문장 분리 결과가 없음)")
                res.new_chunks.extend(chunks)
                res.used.append(art)
            except Exception as exc:
                res.failed.append(f"{getattr(art, 'url', '?')}: {exc}")
            on_progress(40 + int(10 * n / len(unique)), None)             # 청킹 구간은 진행률 40~50%

        if not res.new_chunks:                      # 새로 저장할 청크가 없으면 임베딩·저장 생략
            return res

        on_progress(50, f"임베딩 중 (청크 {len(res.new_chunks)}개)")
        embeddings, new_store = self.__embedder.embed(res.new_chunks)

        on_progress(76, "벡터 DB에 저장 중")
        self.__repository.add(new_store, embeddings, res.used)
        return res

    def run(self, text, qid, on_progress=no_progress) -> dict:
        """질문 하나에 대해 검색어 생성부터 DB 저장까지 실행하고, 이 질문의 근거 정보를 dict로 반환한다."""
        on_progress(10, "LLM 검색어 생성 및 뉴스 검색·관련 기사 수집 중")
        try:
            # 이미 DB에 있는 기사 ID를 넘겨 중복 수집을 피함
            got = self.__source.collect(text, self.__repository.known_article_ids())
        except Exception as exc:
            traceback.print_exc()
            raise RuntimeError(f"기사 수집 실패: {exc}") from exc

        if not got.question.get("queries"):
            raise ValueError("입력 문장에서 검색어를 생성하지 못했습니다. 조금 더 구체적으로 입력해 주세요.")

        fresh = apply_cleaners(got.articles, self.__cleaners)   # 추가 정제(없으면 그대로)
        res = self.ingest(fresh, on_progress)                   # 청킹 → 임베딩 → 저장

        return {
            "qid": qid,
            "keywords": got.question["keywords"], "queries": got.question["queries"],
            "found": len(fresh) + len(got.reused_article_ids), "new_articles": len(res.used),   # 수집 건수 / 새로 저장된 건수
            "failed": res.failed,                       # 청킹에 실패한 기사와 사유
        }
