"""처리 결과 → UI 응답 형식 변환. 노트북 cell 23의 _fmt_date(), _answer_lines(), _to_ui_payload()."""
from __future__ import annotations

from ..domain import CITATION, CITATION_BLOCK
from ..settings import AskConfig


def _fmt_date(value):
    """'2026-11-20T09:30:00' 같은 날짜를 '2026-11-20 09:30' 형태로 다듬는다. 값이 없거나 '미확인'이면 빈 문자열."""
    value = str(value or "")
    return value[:16].replace("T", " ") if value and value != "미확인" else ""


def answer_lines(answer):
    """답변을 문장 단위로 나누고, 끝의 [근거 N] 묶음을 번호 목록으로 분리한다."""
    out = []
    for line in (answer or "").splitlines():
        line = line.strip()
        if not line:
            continue
        m = CITATION_BLOCK.search(line)   # 줄 끝의 [근거 1][근거 2] 묶음 찾기
        if m:
            # 인용 번호를 추출하되 중복은 제거하고 순서는 유지
            cites = list(dict.fromkeys(int(n) for n in CITATION.findall(m.group(0))))
            out.append({"text": line[:m.start()].strip(), "cites": cites})
        else:
            out.append({"text": line, "cites": []})
    return out


def to_ui_payload(rag, retrieved, plain, elapsed_ms, info, config=None):
    """RAG 결과를 프론트엔드가 쓰는 JSON 구조로 변환한다. config: AskConfig (snippet_chars, related_min_score)"""
    config = config if config is not None else AskConfig()
    # chunk_id → 청크 본문 매핑 (출처 스니펫 만들 때 사용)
    text_by_chunk = {c.get("chunk_id"): c.get("text", "") for c in retrieved}

    def snippet(cid):
        # 청크 본문을 snippet_chars 길이로 잘라 미리보기로 사용
        t = text_by_chunk[cid].strip()
        return t[:config.snippet_chars] + ("…" if len(t) > config.snippet_chars else "")

    # 출처(기사) 목록: 번호, 제목, 언론사, 날짜, URL, 인용된 구절 미리보기
    sources = [{
        "number": s.get("number"),
        "title": s.get("title") or "미확인",
        "press": s.get("press") if s.get("press") != "미확인" else "",
        "published_at": _fmt_date(s.get("published_at")),
        "url": s.get("url") or "",
        "snippets": [snippet(cid) for cid in s.get("chunk_ids", []) if cid in text_by_chunk],
    } for s in rag.get("sources", [])]

    gen = rag.get("generation") or {}      # 생성 메타데이터(소요 시간, 모델명 등)
    val = rag.get("validation") or {}      # 자동 검증 결과
    insufficient = bool(rag.get("insufficient_evidence"))

    # '근거 부족'일 때 사용자에게 보여줄 이유 문구를 상황별로 결정
    reason = ""
    if insufficient:
        if not retrieved and info.get("found", 0) == 0:
            reason = ("네이버 뉴스 검색에서 근거로 쓸 기사를 찾지 못했습니다. "
                      "키워드: " + ",".join(info.get("keywords", [])) + " — 표현을 바꾸거나 더 구체적으로 입력해 보세요.")
        elif not retrieved:
            reason = (f"관련 기사 {info.get('found', 0)}건을 수집했지만 입력과의 유사도 기준"
                      f"({config.related_min_score})을 넘는 구절이 없습니다.")
            if info.get("failed"):
                reason += f" (처리 실패 기사 {len(info['failed'])}건)"
        else:
            reason = "수집한 근거 기사만으로는 질문에 직접 답할 수 없다고 모델이 판단했습니다."

    return {
        "question": rag.get("question"),
        "answer": rag.get("answer", ""),
        "answer_lines": [] if insufficient else answer_lines(rag.get("answer", "")),  # 문장별 + 인용 번호
        "insufficient": insufficient,
        "insufficient_reason": reason,
        "sources": sources,
        "source_count": len(sources),
        "chunk_count": sum(len(s.get("chunk_ids", [])) for s in rag.get("sources", [])),
        "keywords": info.get("keywords", []),          # 질문에서 뽑은 검색 키워드
        "queries": info.get("queries", []),            # 실제 네이버에 보낸 검색어
        "related_found": info.get("found", 0),         # 수집된 기사 수
        "validation": {"ok": bool(val.get("auto_checks_ok", True)), "errors": val.get("errors", []),
                       "checked_lines": val.get("checked_lines", 0)},
        "generation_ms": gen.get("generation_time_ms") if gen else None,
        "total_ms": round(elapsed_ms, 1),
        "model": gen.get("model") if gen else None,
        "truncated": bool(gen.get("truncated")) if gen else False,   # 답변이 길이 제한으로 잘렸는지
        "plain_answer": plain.get("answer") if plain else None,      # 일반 LLM 비교 답변
    }
