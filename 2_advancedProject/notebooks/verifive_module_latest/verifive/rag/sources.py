# CELL 17. 검색 결과 정규화·기사 단위 출처 병합·프롬프트 구성
#
# 이 셀의 구성과 데이터 흐름
#   검색 결과(청크 목록)
#     → normalize_chunks : 입력 형태를 통일하고 빈 본문을 거부
#     → group_sources    : 같은 기사의 청크를 하나의 '출처'로 묶고, 인용 가능한 기사에만 [근거 N] 번호를 부여
#     → build_prompt     : 질문 + 출처들을 모델에 줄 하나의 프롬프트 텍스트로 만듦
#   (normalize_url은 group_sources가 같은 기사를 판별할 때 쓰는 도우미)

from urllib.parse import urlsplit, urlunsplit, urlencode, parse_qsl

from .settings import CITABLE_SOURCE_TYPES

def normalize_url(value):
    """추적 매개변수 차이로 같은 기사가 여러 출처로 나뉘지 않게 URL을 정규화한다."""
    # 문자열이 아니거나 공백뿐이면 URL이 없는 것으로 보고 빈 문자열 반환
    if not isinstance(value, str) or not value.strip():
        return ""
    parts = urlsplit(value.strip())      # URL을 (스킴, 도메인, 경로, 쿼리, 프래그먼트)로 분해
    # 쿼리 문자열을 (키, 값) 쌍으로 풀어서, 광고·추적용 매개변수(utm_*, fbclid, gclid, spm)는 버리고 나머지만 다시 조립
    query = urlencode([
        (key, val) for key, val in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid", "spm"}
    ])
    # 마지막 인자 ""는 '#...' 프래그먼트를 제거한다는 뜻. 같은 기사의 URL이 같은 문자열이 되도록 맞춤
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, ""))


def normalize_chunks(chunks):
    """팀 검색 dict와 Document 입력을 같은 형태로 바꾸고 빈 근거를 조기에 거부한다."""
    # 검색 결과는 list 또는 tuple이어야 한다 (문자열·단일 dict 같은 잘못된 입력을 초기에 차단)
    if not isinstance(chunks, (list, tuple)):
        raise TypeError("검색 결과는 dict 또는 Document의 list/tuple이어야 합니다.")
    normalized = []
    for index, item in enumerate(chunks, 1):     # index는 오류 메시지에 쓸 1부터 시작하는 번호
        # LangChain의 Document처럼 page_content 속성이 있는 객체면 {"text", "metadata"} dict로 변환
        if hasattr(item, "page_content"):
            item = {"text": item.page_content, "metadata": getattr(item, "metadata", {})}
        if not isinstance(item, dict):
            raise TypeError(f"검색 결과 {index}은 dict 또는 Document여야 합니다.")
        # 호출자의 검색 결과와 metadata를 변경하지 않도록 얕은 복사본을 사용한다.
        chunk = dict(item)
        # 본문 키가 text가 아니라 page_content로 들어온 경우도 text로 통일
        chunk["text"] = chunk.get("text", chunk.get("page_content", ""))
        # metadata가 없거나 None이어도 빈 dict로 맞추고, 복사해서 원본을 보호
        chunk["metadata"] = dict(chunk.get("metadata") or {})
        # 본문이 문자열이 아니거나 공백뿐이면 근거로 쓸 수 없으므로 조기에 거부
        if not isinstance(chunk["text"], str) or not chunk["text"].strip():
            raise ValueError(f"검색 결과 {index}의 본문이 비어 있습니다.")
        normalized.append(chunk)
    return normalized


def group_sources(chunks, citable_types=None):
    """청크 순서를 유지하면서 URL(없으면 article_id) 기준으로 기사 번호를 병합한다.

    ★ 변경: source_type 이 citable_types(기본 CITABLE_SOURCE_TYPES)에 있는 기사만 [근거 N] 번호를 받고,
    나머지(검증 대상 기사)는 number=None 으로 프롬프트에는 보이지만 인용할 수 없다.
    """
    # 인용 허용 종류를 인자로 받고, 없으면 CELL 16의 기본값(("related",))을 사용
    citable_types = tuple(citable_types or CITABLE_SOURCE_TYPES)   # ★ 추가
    sources, indexes = [], {}      # sources: 기사 단위 출처 목록, indexes: {기사 키: sources 안의 위치}
    next_number = 1                                                # ★ 추가: 인용 가능한 기사에만 1부터 순서대로 부여
    for index, chunk in enumerate(chunks, 1):
        metadata = chunk["metadata"]
        url = normalize_url(metadata.get("url"))
        # 같은 기사를 판별하는 키. 우선순위: URL → article_id → chunk_id → 순번(최후 수단)
        # 같은 키를 가진 청크는 한 기사의 청크로 보고 하나의 출처로 묶는다.
        key = (f"url:{url}" if url else
               f"article:{chunk.get('article_id')}" if chunk.get("article_id") else
               f"chunk:{chunk.get('chunk_id')}" if chunk.get("chunk_id") else f"unknown:{index}")
        if key not in indexes:         # 처음 보는 기사면 새 출처 항목을 만든다
            indexes[key] = len(sources)
            source_type = chunk.get("source_type") or "input"      # ★ 추가: 구분값이 없는 예전 저장본은 input 으로 간주
            number = None                                          # ★ 추가: 인용 불가 기사는 번호 없음
            if source_type in citable_types:
                number = next_number                               # 인용 가능한 기사에만 번호를 주고
                next_number += 1                                   # 다음 번호로 넘어감 (번호가 빠짐없이 1, 2, 3 …이 되도록)
            sources.append({
                "number": number,                                  # ★ 변경: len(sources) + 1 → 인용 가능 기사만 번호
                "source_type": source_type,                        # ★ 추가: input / related
                "title": metadata.get("title") or "미확인",         # 값이 없으면 '미확인'으로 표시
                "press": metadata.get("press") or "미확인",
                "published_at": metadata.get("published_at") or "미확인",
                "author": metadata.get("author") or "미확인",
                "url": url,
                "article_id": chunk.get("article_id"),
                "chunk_ids": [],       # 이 기사에 속한 청크 ID들 (아래에서 채움)
                "chunks": [],          # 이 기사에 속한 청크 객체들 (아래에서 채움)
            })
        # 이미 만들어진(또는 방금 만든) 출처 항목을 찾아 이 청크를 추가
        source = sources[indexes[key]]
        source["chunk_ids"].append(chunk.get("chunk_id"))
        source["chunks"].append(chunk)
    return sources


def build_prompt(question, sources):
    """전체 근거를 한 번에 제공해 청크별 반복 호출과 사전 문장 필터링을 없앤다.

    ★ 변경: 검증 대상 기사(인용 불가)와 근거 기사([근거 N])를 구분해 제시한다. 발행일은 유지한다.
    """
    def block(source):
        # 기사 하나를 '라벨 + 메타데이터 + 청크 본문들'의 텍스트 블록으로 만든다.
        # 번호가 없으면 검증 대상 기사, 번호가 있으면 [근거 N]
        if source["number"] is None:
            label = "[검증 대상 기사 · 인용 불가]"
        elif source["source_type"] == "input":
            label = f"[근거 {source['number']}] (검증 대상 기사)"     # CITABLE_SOURCE_TYPES 에 input 을 넣었을 때만 해당
        else:
            label = f"[근거 {source['number']}]"
        lines = [
            label,
            f"기사 제목: {source['title']}", f"언론사: {source['press']}",
            f"발행일: {source['published_at']}",
        ]
        # 이 기사의 청크를 모두 이어 붙인다. 청크 ID를 함께 보여줘 모델이 어느 구절인지 구분할 수 있게 함
        for chunk in source["chunks"]:
            lines.append(f"청크 {chunk.get('chunk_id') or '미확인'}:\n{chunk['text'].strip()}")
        return "\n".join(lines)

    # 번호가 없는 기사(인용 불가)와 있는 기사(인용 가능)를 나눠서 블록으로 변환
    uncited = [block(s) for s in sources if s["number"] is None]
    cited = [block(s) for s in sources if s["number"] is not None]
    parts = [f"질문: {question.strip()}"]       # 프롬프트의 맨 앞은 질문
    if uncited:
        # 시스템 프롬프트의 '[검증 대상 기사 · 인용 불가]' 규칙과 짝을 이루는 구역
        parts.append("■ 검증 대상 기사 (주장 파악용 · 인용 금지)\n\n" + "\n\n".join(uncited))
    if cited:
        parts.append("■ 근거 기사 (인용 가능)\n\n" + "\n\n".join(cited))
    return "\n\n".join(parts)    # 구역 사이는 빈 줄로 구분해 하나의 텍스트로 반환
