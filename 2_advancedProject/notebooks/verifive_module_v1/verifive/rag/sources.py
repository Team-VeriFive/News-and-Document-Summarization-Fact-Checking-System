"""검색 결과 정규화·기사 단위 출처 병합·프롬프트 구성. 노트북 CELL 17.

데이터 흐름: 검색 결과(청크 목록)
  → normalize_chunks : 입력 형태를 통일하고 빈 본문을 거부
  → group_sources    : 같은 기사의 청크를 하나의 '출처'로 묶고, 인용 가능한 기사에만 [근거 N] 번호를 부여
  → build_prompt     : 질문 + 출처들을 모델에 줄 하나의 프롬프트 텍스트로 만듦
"""
from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from ..settings import GenerationConfig


def normalize_url(value):
    """추적 매개변수 차이로 같은 기사가 여러 출처로 나뉘지 않게 URL을 정규화한다."""
    if not isinstance(value, str) or not value.strip():
        return ""
    parts = urlsplit(value.strip())
    # 광고·추적용 매개변수(utm_*, fbclid, gclid, spm)는 버리고 나머지만 다시 조립
    query = urlencode([
        (key, val) for key, val in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid", "spm"}
    ])
    # 프래그먼트('#...')는 제거해 같은 기사의 URL이 같은 문자열이 되도록 맞춤
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def normalize_chunks(chunks):
    """검색 결과 dict와 Document 입력을 같은 형태로 바꾸고 빈 근거를 조기에 거부한다."""
    if not isinstance(chunks, (list, tuple)):
        raise TypeError("검색 결과는 dict 또는 Document의 list/tuple이어야 합니다.")
    normalized = []
    for index, item in enumerate(chunks, 1):
        # LangChain의 Document처럼 page_content 속성이 있는 객체면 {"text", "metadata"} dict로 변환
        if hasattr(item, "page_content"):
            item = {"text": item.page_content, "metadata": getattr(item, "metadata", {})}
        if not isinstance(item, dict):
            raise TypeError(f"검색 결과 {index}은 dict 또는 Document여야 합니다.")
        # 호출자의 검색 결과와 metadata를 변경하지 않도록 얕은 복사본을 사용한다.
        chunk = dict(item)
        chunk["text"] = chunk.get("text", chunk.get("page_content", ""))
        chunk["metadata"] = dict(chunk.get("metadata") or {})
        if not isinstance(chunk["text"], str) or not chunk["text"].strip():
            raise ValueError(f"검색 결과 {index}의 본문이 비어 있습니다.")
        normalized.append(chunk)
    return normalized


def group_sources(chunks, citable_types=None):
    """청크 순서를 유지하면서 URL(없으면 article_id) 기준으로 기사 번호를 병합한다.

    source_type이 citable_types(기본: GenerationConfig.citable_source_types)에 있는 기사만 [근거 N] 번호를 받고,
    나머지(검증 대상 기사)는 number=None으로 프롬프트에는 보이지만 인용할 수 없다.
    """
    citable_types = tuple(citable_types or GenerationConfig.citable_source_types)
    sources, indexes = [], {}      # sources: 기사 단위 출처 목록, indexes: {기사 키: sources 안의 위치}
    next_number = 1                # 인용 가능한 기사에만 1부터 순서대로 부여
    for index, chunk in enumerate(chunks, 1):
        metadata = chunk["metadata"]
        url = normalize_url(metadata.get("url"))
        # 같은 기사를 판별하는 키. 우선순위: URL → article_id → chunk_id → 순번(최후 수단)
        key = (f"url:{url}" if url else
               f"article:{chunk.get('article_id')}" if chunk.get("article_id") else
               f"chunk:{chunk.get('chunk_id')}" if chunk.get("chunk_id") else f"unknown:{index}")
        if key not in indexes:
            indexes[key] = len(sources)
            source_type = chunk.get("source_type") or "input"      # 구분값이 없는 예전 저장본은 input으로 간주
            number = None                                          # 인용 불가 기사는 번호 없음
            if source_type in citable_types:
                number = next_number
                next_number += 1
            sources.append({
                "number": number,
                "source_type": source_type,
                "title": metadata.get("title") or "미확인",
                "press": metadata.get("press") or "미확인",
                "published_at": metadata.get("published_at") or "미확인",
                "author": metadata.get("author") or "미확인",
                "url": url,
                "article_id": chunk.get("article_id"),
                "chunk_ids": [],
                "chunks": [],
            })
        source = sources[indexes[key]]
        source["chunk_ids"].append(chunk.get("chunk_id"))
        source["chunks"].append(chunk)
    return sources


def build_prompt(question, sources):
    """전체 근거를 한 번에 제공하는 사용자 메시지. 검증 대상 기사(인용 불가)와 근거 기사([근거 N])를 구분해 제시한다."""
    def block(source):
        # 기사 하나를 '라벨 + 메타데이터 + 청크 본문들'의 텍스트 블록으로 만든다.
        if source["number"] is None:
            label = "[검증 대상 기사 · 인용 불가]"
        elif source["source_type"] == "input":
            label = f"[근거 {source['number']}] (검증 대상 기사)"     # citable_source_types에 input을 넣었을 때만 해당
        else:
            label = f"[근거 {source['number']}]"
        lines = [
            label,
            f"기사 제목: {source['title']}", f"언론사: {source['press']}",
            f"발행일: {source['published_at']}",
        ]
        for chunk in source["chunks"]:
            lines.append(f"청크 {chunk.get('chunk_id') or '미확인'}:\n{chunk['text'].strip()}")
        return "\n".join(lines)

    uncited = [block(s) for s in sources if s["number"] is None]
    cited = [block(s) for s in sources if s["number"] is not None]
    parts = [f"질문: {question.strip()}"]
    if uncited:
        # 시스템 프롬프트의 '[검증 대상 기사 · 인용 불가]' 규칙과 짝을 이루는 구역
        parts.append("■ 검증 대상 기사 (주장 파악용 · 인용 금지)\n\n" + "\n\n".join(uncited))
    if cited:
        parts.append("■ 근거 기사 (인용 가능)\n\n" + "\n\n".join(cited))
    return "\n\n".join(parts)
