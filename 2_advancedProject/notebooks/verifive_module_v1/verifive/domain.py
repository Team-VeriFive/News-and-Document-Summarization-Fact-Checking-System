"""계층 사이에서 주고받는 공통 데이터 형식.

청크 형식 (ArticleChunker가 만들고 ChunkEmbedder·저장소·검색기가 쓰는 dict):
    {"chunk_id": str, "article_id": str(기사 URL), "chunk_index": int, "text": str,
     "token_count": int, "embedding_token_count": int,
     "metadata": {"title", "url", "press", "published_at", ...}}

검색 결과 형식 (Searcher.search()가 돌려주는 dict): 청크 형식에 metadata 키를 펼쳐 넣고
    "score": float, "retrieval_group": "related", "source_type": "related"를 더한 것.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

Chunk = dict[str, Any]
SearchHit = dict[str, Any]

# 진행률 콜백: (퍼센트, 단계 설명 또는 None) -> None
ProgressFn = Callable[[int, Optional[str]], None]


def no_progress(percent: int, stage: Optional[str] = None) -> None:
    """진행률 콜백을 넘기지 않았을 때 쓰는 기본 함수. 아무것도 하지 않는다."""


@dataclass
class Article:
    """기사 한 건 (수집 → 정제 → 검증 단계가 같은 객체를 주고받음)."""
    url: Optional[str] = None                     # 기사 주소(네이버 기사 URL)
    title: Optional[str] = None                   # 기사 제목
    raw_body: str = ""                            # 정제 전 본문
    body: str = ""                                # 정제 후 본문
    published_at: Optional[str] = None            # 발행 일시
    press: Optional[str] = None                   # 언론사명
    doc_type: str = "news"
    clean_log: list = field(default_factory=list) # 정제 로그
    warnings: list = field(default_factory=list)  # 경고 목록


# 추가 정제 단계: article -> article(수정본) 또는 None(버림)
ArticleCleaner = Callable[[Article], Optional[Article]]


def article_key(art) -> str:
    """기사 식별자. Article에는 article_id가 없으므로 URL을 쓴다."""
    return getattr(art, "article_id", None) or art.url


@dataclass
class CollectResult:
    """수집처(ArticleSource)가 돌려주는 공통 결과 형식."""
    question: dict                                          # {"keywords": [...], "queries": [...]}
    articles: list = field(default_factory=list)            # 이번에 새로 수집한 기사
    reused_article_ids: set = field(default_factory=set)    # 이미 DB에 있어 연결만 할 기사


@dataclass
class IngestResult:
    """EvidencePipeline.ingest() 한 번의 결과 요약."""
    used: list = field(default_factory=list)       # 청킹에 성공한 기사
    failed: list = field(default_factory=list)     # "url: 사유"
    new_chunks: list = field(default_factory=list) # 이번에 새로 만든 청크

# ── 답변 인용 형식 [근거 N] ──
# 생성기(rag)가 만드는 답변과 UI 응답 변환(api)이 함께 쓰는 약속이다. (노트북 CELL 16의 정규식)
# 줄 끝에 붙은 인용 묶음 전체. 예: "...했다. [근거 1] [근거 2]"에서 "[근거 1] [근거 2]"
CITATION_BLOCK = re.compile(r"(?:\[근거 [1-9]\d*\])(?:\s*\[근거 [1-9]\d*\])*$")
# [근거 N] 하나에서 번호 N만 뽑는다. 예: "[근거 3]" → "3"
CITATION = re.compile(r"\[근거 ([1-9]\d*)\]")
