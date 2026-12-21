# cell 23. UI 구현부
import os
import queue
import re
import threading
import time
import traceback
import uuid
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel
from pyngrok import ngrok, conf
from psycopg.types.json import Jsonb   # 답변 dict를 JSONB 컬럼에 넣을 때 사용

from ..database import DATABASE
from ..embedding import (create_model, init_configs_from_model, check_config_ids,
                         CHUNK_CONFIG, EMBEDDING_CONFIG, ArticleChunker, ChunkEmbedder)
from ..pipeline import EvidencePipeline, NaverNewsSource, VectorRepository
from ..rag import _get_generator, CITATION, CITATION_BLOCK
# ASK_CONFIG는 search/evidence.py에 정의되어 있습니다. (EvidenceSearchManager도 같은 값을 읽음)
from ..search import EvidenceSearchManager, ASK_CONFIG

# ──────────────── 요청 모델·설정 ────────────────
class AskInput(BaseModel):
    question: str
    compare: bool = False      # True면 근거 없는 일반 LLM 답변도 함께 생성

SNIPPET_CHARS = 220              # 결과창에 보여 줄 참조 구절 길이
MAX_QUESTION_CHARS = 2000

# 화면 HTML은 같은 폴더의 index.html에 있습니다.
HTML = Path(__file__).with_name("index.html").read_text(encoding="utf-8")

# ════════════════════════════════════════════════════════════════════
# 이 셀의 전체 구조 (평가·배치 기능이 빠진 간소화 버전)
#   1) 작업 상태 저장소(jobs)와 작업 큐(_job_queue) 준비
#   2) 근거 수집 파이프라인(EvidencePipeline) 조립
#   3) 별도 DB 전용 RAG 및 스냅샷 제거
#   4) 질문 처리 로직 (수집 → 검색 → 답변 → 사실 판정)
#   5) FastAPI 엔드포인트
#   6) uvicorn 서버 + ngrok 터널 실행, 메인 스레드에서 GPU 작업 처리
#
# ════════════════════════════════════════════════════════════════════

# ──────────────── 작업 큐: GPU를 쓰는 모든 처리는 모델을 적재한 메인 스레드에서 순서대로 (셀 맨 아래 참고) ────────────────

# 작업 상태 저장소. {job_id: {"status", "percent", "stage", "error", "result", ...}}
# 프론트엔드가 /api/ask/status/{job_id}를 폴링해서 진행률을 읽어가는 곳입니다.
jobs = {}

# 질문별 수집 결과 캐시. 셀을 다시 실행해도 기존 캐시를 유지하려고 globals()에서 먼저 찾습니다.
query_cache = globals().get("query_cache") or {}   # {질문 ID: 수집 결과 요약} 같은 질문은 네이버 재수집 생략

# 작업 큐: API 스레드가 작업을 넣고, 메인 스레드의 _worker가 하나씩 꺼내 처리합니다.
_job_queue = queue.Queue()


def _set(job_id, **kw):
    """jobs[job_id]의 상태 값(percent, stage, status 등)을 갱신하는 헬퍼."""
    jobs[job_id].update(kw)


def _fmt_date(value):
    """'2026-11-20T09:30:00' 같은 날짜를 '2026-11-20 09:30' 형태로 다듬는다. 값이 없거나 '미확인'이면 빈 문자열."""
    value = str(value or "")
    return value[:16].replace("T", " ") if value and value != "미확인" else ""


# ──────────────── 근거 수집 파이프라인 연결 (cell_pipeline.py의 EvidencePipeline 조립) ────────────────
def _build_pipeline():
    # 청킹 임베딩 모델 생성 (전역 model로 두어 검색 시 질문 임베딩에도 같이 사용)
    global model
    model = create_model()
    # 변경: 모델에서 설정 기록값을 채우고 청킹·임베딩 설정이 맞는지 확인합니다.
    init_configs_from_model(model, CHUNK_CONFIG, EMBEDDING_CONFIG)
    # 변경: 현재 설정이 DB에 등록되어 있는지 확인하고 설정 ID를 채웁니다. (없으면 여기서 오류)
    check_config_ids()
    # 앞 셀에서 만든 repository(누적 벡터 DB)가 있으면 이어서 쓰고, 없으면 SAVE_DIR에서 복원/새로 생성
    # 변경: 기존 객체 재사용은 유지하되 Drive 복원 없이 DB 저장 객체를 생성합니다.
    repo = globals().get("repository") or VectorRepository()
    # 변경: CELL 11의 CHUNK_CONFIG, CELL 12의 EMBEDDING_CONFIG를 사용합니다.
    # 파이프라인 = 키워드 추출 → 기사 수집 → 청킹 → 임베딩 → 저장 을 묶은 객체
    return EvidencePipeline(
        source=NaverNewsSource(),      # 다른 수집원은 ArticleSource만 구현해 교체
        chunker=ArticleChunker(model, config=CHUNK_CONFIG),        # 의미 기반 청킹
        embedder=ChunkEmbedder(model, config=EMBEDDING_CONFIG),    # 청크 임베딩(BGE-M3)
        repository=repo,                                   # DB 저장소
        cleaners=[],                                       # 필요하면 정제 함수 추가
    )


def _collect_evidence(job_id, text, qid):
    """UI 쪽 역할: 캐시 확인, 진행률 표시, 전역 상태 동기화. 실제 처리는 pipeline.run()."""
    if qid in query_cache:                                          # 같은 질문을 다시 한 경우
        _set(job_id, percent=50, stage="이전에 수집한 근거 기사를 재사용합니다")
        return query_cache[qid]

    def progress(percent, stage=None):
        # 파이프라인이 호출하는 콜백. 진행률과 단계 문구를 jobs에 반영
        _set(job_id, percent=percent, **({"stage": stage} if stage else {}))

    # 키워드 추출 → 네이버 수집 → 청킹 → 임베딩 → 저장까지 한 번에 실행
    info = pipeline.run(text, qid, on_progress=progress)

    query_cache[qid] = info                                         # 다음 같은 질문을 위해 캐시
    return info

def _answer_question(job_id, text, compare):
    """근거 수집 → 검색 → RAG 답변(+일반 LLM 답변). (rag, retrieved, plain, info) 반환."""
    # 질문 ID: 공백 정리 + 대소문자 무시 → 같은 질문이면 같은 ID가 되어 캐시가 적중
    qid = " ".join(text.split()).casefold()

    info = _collect_evidence(job_id, text, qid)

    # 누적 DB의 청크를 검색
    _set(job_id, percent=80, stage="관련 구절 검색 중")
    # pgvector로 검색. 전체 벡터 불러오기·병합 없음.
    # 변경: 기사·브리핑을 검색해 합친 결과를 받습니다. (개수·기준 점수는 ASK_CONFIG)
    # 변경: 키워드 검색 대상으로 이번 질문의 수집 기사 ID(= URL)를 넘깁니다.
    retrieved = vector_search_manager.search(text, info["article_ids"])

    # 근거 기반 답변 (근거가 없으면 모델을 호출하지 않고 '근거 부족' 반환)
    _set(job_id, percent=85, stage="근거 기반 답변 생성 중 (첫 실행은 모델 적재로 오래 걸릴 수 있습니다)")
    gen = _get_generator()
    rag = gen.create_response(text, retrieved)
    plain = None
    if compare:   # 비교 옵션이 켜져 있으면 근거 없는 일반 LLM 답변도 생성
        _set(job_id, percent=95, stage="일반 LLM 답변 생성 중")
        plain = gen.create_plain_response(text)
    return rag, retrieved, plain, info

# ──────────────── 질문 주장 판정 (⭕ / ❌ / 🔺) ────────────────

# 판정 결과별 이모지와 라벨
VERDICT_META = {
    "TRUE":         {"emoji": "⭕", "label": "사실"},
    "FALSE":        {"emoji": "❌", "label": "사실 아님"},
    "INSUFFICIENT": {"emoji": "🔺", "label": "근거 부족"},
}

# 판정용 시스템 프롬프트: 질문 속 '주장'을 답변이 긍정/부정/확정불가 중 어떻게 다루는지 한 단어로 분류
VERDICT_SYSTEM_PROMPT = """당신은 사실 검증 판정기입니다.
[질문]에 포함된 '주장'을 [근거 기반 답변]이 어떻게 다루는지 분석해 아래 4가지 중 하나로만 분류하세요.

[분류 기준]
- TRUE: [근거 기반 답변]이 질문의 모든 주장을 '사실이다', '맞다', '존재한다', '발생했다'고 명확히 뒷받침하는 경우.
- FALSE: [근거 기반 답변]이 질문의 주장 중 하나 이상을 '사실과 다르다', '반대다', '아니다'라고 밝히거나, 주장과 양립할 수 없는 반대 사실을 근거로 제시한 경우.
- INSUFFICIENT: [근거 기반 답변]이 '확인되지 않는다', '보도가 없다', '단정할 수 없다'고 답했거나, 질문과 다른 주제만 다루어 참/거짓을 확정할 수 없는 경우.
- NONE: 질문이 '어떻게', '왜', '무엇을', '얼마나' 등 참/거짓이나 존재 여부를 묻지 않는 단순 정보 탐색형 질문인 경우.

[핵심 판정 규칙]
1. 판정 기준: 답변 문장의 분위기가 아니라 '질문 속 주장'의 성립 여부를 기준으로 판정하세요.
2. 복합 주장 우선순위: 질문에 주장이 둘 이상이면 아래 순서를 엄격히 따르세요.
   - 하나라도 반대로 보도되었다고 밝히면 → FALSE
   - 반박은 없으나 하나라도 확인되지 않았다고 하면 → INSUFFICIENT
   - 모든 주장이 근거로 확인되면 → TRUE
3. 부정적 어휘 함정 주의: 답변에 '부정행위', '허위', '사기', '논란' 같은 부정적 단어가 있더라도, 질문이 묻는 핵심 사건이나 대상이 '실제로 존재한다/발생했다'고 확인해 준 것이면 FALSE가 아니라 TRUE입니다.
4. 언급 없음과 거짓 구분: 근거에 보도가 없다는 이유만으로 FALSE로 판정하지 마세요. 확인 불가나 주제 이탈은 반드시 INSUFFICIENT입니다.
5. 추론 금지: 답변에 적혀 있지 않은 외부 지식이나 사실을 임의로 보태어 판정하지 마세요.

[판정 예시]
- 질문: "A가 B했다는 게 사실이야?" / 답변: "근거 기사에 따르면 A는 B하지 않았습니다." → FALSE
- 질문: "A가 다른 회사 대표로 옮겼어?" / 답변: "A는 원래 회사 대표로 복귀한 것으로 보도되었습니다." → FALSE
- 질문: "컨닝 전문 조직이 실제로 있어?" / 답변: "수사 결과 부정행위를 도운 컨닝 전문 조직이 적발되었습니다." → TRUE
- 질문: "A가 B했다는 게 사실이야?" / 답변: "수집한 기사에서는 A가 B했다는 보도가 확인되지 않습니다." → INSUFFICIENT
- 질문: "A가 B했다는 게 사실이야?" / 답변: "근거 기사에서는 A가 C를 제안했다는 내용만 다뤘습니다." → INSUFFICIENT
- 질문: "기준금리가 왜 올랐어?" / 답변: "물가 상승을 억제하기 위해 금리를 인상했습니다." → NONE

반드시 영어 단어 TRUE, FALSE, INSUFFICIENT, NONE 중 한 단어만 출력하세요."""

# 모델 출력에서 판정 단어를 찾는 정규식
_VERDICT_WORD = re.compile(r"\b(TRUE|FALSE|INSUFFICIENT|NONE)\b")


def _judge_claim(text, rag, payload):
    """TRUE/FALSE/INSUFFICIENT 중 하나의 dict를 반환. 판정 대상이 아니거나 실패하면 None(배지 숨김)."""
    # 근거 기사 없음 / 유사도 미달 / 모델이 '근거 부족'으로 답함 → LLM 호출 없이 🔺
    if payload["insufficient"]:
        return {"verdict": "INSUFFICIENT", **VERDICT_META["INSUFFICIENT"]}

    # 답변에서 [근거 N] 인용 표기를 제거해 판정 모델에 깨끗한 문장만 전달
    clean = CITATION.sub("", rag.get("answer", "")).strip()
    try:
        # 답변 생성에 쓰는 같은 모델을 재사용해 판정 (system + user 메시지)
        raw, _ = _get_generator().generate([
            {"role": "system", "content": VERDICT_SYSTEM_PROMPT},
            {"role": "user", "content": f"[질문]\n{text}\n\n[근거 기반 답변]\n{clean}"},
        ])
    except Exception:
        traceback.print_exc()          # 판정이 실패해도 답변 표시는 막지 않는다
        return None

    m = _VERDICT_WORD.search(raw.upper())   # 출력에서 판정 단어 추출
    print(f"[판정 디버그] raw={raw!r} → {m.group(1) if m else None}")
    if not m or m.group(1) == "NONE":       # 판정 불가이거나 서술형 질문이면 배지를 숨김
        return None
    return {"verdict": m.group(1), **VERDICT_META[m.group(1)]}


def _run_job(job_id, text, compare):
    """질문 1개를 처음부터 끝까지 처리하는 단일 작업. 결과는 jobs[job_id]["result"]에 저장."""
    started = time.perf_counter()    # 전체 소요 시간 측정 시작
    _set(job_id, status="running", percent=2, stage="처리 시작")


    # 근거 기반 RAG 답변(+선택적으로 일반 LLM 답변)
    rag, retrieved, plain, info = _answer_question(job_id, text, compare)
    # 결과를 UI 응답 형식으로 변환
    result = _to_ui_payload(rag, retrieved, plain, (time.perf_counter() - started) * 1000, info)

    _set(job_id, percent=98, stage="사실 여부 판정 중")
    result["claim_verdict"] = _judge_claim(text, rag, result)   # ⭕/❌/🔺 배지

    save_answer(text, result)    # 질문 원문과 결과를 함께 저장

    _set(job_id, status="done", percent=100, stage="완료", result=result)


def _worker(q):
    """작업 큐 소비자. 메인 스레드에서 실행되며 작업을 하나씩 순서대로 처리한다."""
    while True:
        task = q.get()
        if task is None:      # None은 종료 신호
            break
        job_id, text, compare = task
        try:
            _run_job(job_id, text, compare)
        except Exception as e:
            # 어떤 단계에서 실패했는지 stage와 함께 에러 메시지에 담아 UI로 전달
            traceback.print_exc()
            failed_at = jobs[job_id].get("stage") or ""
            _set(job_id, status="error", stage="실패", error=f"[{failed_at}] {type(e).__name__}: {e}")


# ──────────────── RAG 결과 → UI 응답 형식 ────────────────
def _answer_lines(answer):
    """답변을 문장 단위로 나누고, 끝의 [근거 N] 묶음을 번호 목록으로 분리한다(CELL 15의 정규식 재사용)."""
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


def _to_ui_payload(rag, retrieved, plain, elapsed_ms, info):
    """RAG 결과를 프론트엔드가 쓰는 JSON 구조로 변환한다."""
    # chunk_id → 청크 본문 매핑 (출처 스니펫 만들 때 사용)
    text_by_chunk = {c.get("chunk_id"): c.get("text", "") for c in retrieved}

    def snippet(cid):
        # 청크 본문을 SNIPPET_CHARS 길이로 잘라 미리보기로 사용
        t = text_by_chunk[cid].strip()
        return t[:SNIPPET_CHARS] + ("…" if len(t) > SNIPPET_CHARS else "")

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
                      f"({ASK_CONFIG['related_min_score']})을 넘는 구절이 없습니다.")
            if info.get("failed"):
                reason += f" (처리 실패 기사 {len(info['failed'])}건)"
        else:
            reason = "수집한 근거 기사만으로는 질문에 직접 답할 수 없다고 모델이 판단했습니다."

    return {
        "question": rag.get("question"),
        "answer": rag.get("answer", ""),
        "answer_lines": [] if insufficient else _answer_lines(rag.get("answer", "")),  # 문장별 + 인용 번호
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

#============ DB에 답변 저장 ====================
def save_answer(question_text, result: dict): # 질문과 답변을 저장하고 list_history 에서 목록 조회
    """질문+답변을 한 행으로 INSERT. public_id는 DB 기본값(uuidv7)이 채운다."""
    verdict = (result.get("claim_verdict") or {}).get("verdict") # result 딕셔너리에서 claim_verdict 값을 꺼내온다
    # 에러방지 코드 
    try:
        # with로 연결과 커서를 열고, 블록이 끝나면 자동으로 정리해요. psycopg3 기준으로 정상 종료 시 커밋, 예외 시 롤백한다
        # %s = SQL 인젝션이 방지
        # Jsonb(result) = 파이썬 딕셔너리를 PostgreSQL의 JSONB 컬럼에 저장할 수 있게 감싸주는 psycopg의 어댑터
        with DATABASE.connect() as conn, conn.cursor() as cur:
            cur.execute(
                """INSERT INTO evaluation.questions (question_text, answer_json, verdict) 
                   VALUES (%s, %s, %s)""",   
                (question_text, Jsonb(result), verdict),
            )
    except Exception as exc:
        import traceback
        traceback.print_exc()
        print(f"⚠ 답변 DB 저장 실패: {exc}")   # 저장이 실패해도 예외를 밖으로 던지지 않고 로그만 출


def list_history(limit=50): # limit=50 : 기본 50개 까지만 가져오는 코드
    """대화기록 목록 (최신순). 날짜는 UUID v7에서 추출한다."""
    # uuid_extract_timestamp(public_id) = UUID v7에는 생성 시각이 들어 있어서, 별도의 created_at 컬럼 없이 ID에서 날짜추출
    # WHERE answer_json IS NOT NULL = 답변이 저장되지 않은 행은 제외
    with DATABASE.connect() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT public_id, question_text, verdict,
                      uuid_extract_timestamp(public_id) AS created_at
               FROM evaluation.questions
               WHERE answer_json IS NOT NULL
               ORDER BY public_id DESC LIMIT %s""",  
            (limit,),
        )
        return [
            {"id": str(r[0]), "question": r[1], "verdict": r[2], "created_at": r[3].isoformat()}
            for r in cur.fetchall()
        ]


def get_history_item(public_id):
    # ID로 질문 텍스트와 전체 답변 JSON을 가져옵니다.
    # 가져오는 값 : "question": row[0], "result": row[1] 
    # answer_json = SONB라서 psycopg가 자동으로 딕셔너리 반환
    """기록 하나의 질문과 전체 답변."""
    with DATABASE.connect() as conn, conn.cursor() as cur:
        cur.execute(
            """SELECT question_text, answer_json FROM evaluation.questions
               WHERE public_id = %s""",
            (public_id,),
        )
        row = cur.fetchone()
        return {"question": row[0], "result": row[1]} if row else None



# ──────────────── FastAPI ────────────────
app = FastAPI()

@app.get("/", response_class=HTMLResponse)
def index():
    """메인 화면: index.html에서 읽은 HTML 문자열을 그대로 반환."""
    return HTML


@app.exception_handler(Exception)
async def all_errors(request, exc):
    """처리되지 않은 모든 예외를 콘솔에 출력하고, 500 + 오류 내용을 JSON으로 반환."""
    traceback.print_exc()
    return JSONResponse(status_code=500, content={"detail": f"{type(exc).__name__}: {exc}"})


@app.post("/api/ask")
def ask(body: AskInput):
    """질문을 받아 작업 큐에 넣고 job_id를 즉시 반환한다. (실제 처리는 백그라운드 워커)"""
    question = " ".join((body.question or "").split())   # 공백 정리
    if not question:
        raise HTTPException(status_code=400, detail="내용을 입력해주세요.")
    if len(question) > MAX_QUESTION_CHARS:
        raise HTTPException(status_code=400, detail=f"{MAX_QUESTION_CHARS:,}자 이내로 입력해주세요.")
    if len(jobs) > 100:                                   # 오래된 작업 기록 정리
        for old_id in list(jobs)[:50]:
            jobs.pop(old_id, None)
    job_id = uuid.uuid4().hex[:12]
    jobs[job_id] = {"status": "queued", "percent": 0, "stage": "대기 중", "error": None,
                    "result": None}
    _job_queue.put((job_id, question, body.compare))
    return {"job_id": job_id}


@app.get("/api/ask/status/{job_id}")
def ask_status(job_id: str):
    """프론트엔드가 폴링하는 진행 상태 조회. 완료되면 result에 최종 결과가 들어 있다."""
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="작업을 찾을 수 없습니다.")
    return job

@app.get("/api/history")  # history에서 요청을받으면 아래 함수실행
def api_history():
    return list_history() # 저장된 기록(DB에 저장된 JSON파일)을 불러오는 코드

@app.get("/api/history/{public_id}")  # DB에 public_id 컬럼 경로 이동 
def api_history_item(public_id: uuid.UUID): # FastAPI가 자동으로 UUID 형식 검증 UID 형식이 아니면 422 에러  자동 반환
    item = get_history_item(public_id) # 해당 ID의 기록을 조회
    if not item:
        raise HTTPException(status_code=404, detail="기록을 찾을 수 없습니다.")  # 저장된 기록이 없으면  404 에러 출력
    return item


# ──────────────── 실행: 파이프라인 조립 → 서버·ngrok 실행 → 메인 스레드 작업 처리 ────────────────
# 노트북에서는 셀을 실행하면 바로 돌던 코드입니다. import만으로 서버가 뜨지 않도록 함수 안에 두고, run.ipynb에서 호출합니다.
def run_server():
    """파이프라인을 조립하고 서버를 실행한 뒤, 메인 스레드에서 작업 큐를 처리한다. (■ 중지 전까지 블로킹)"""
    global pipeline, repository, vector_search_manager, server, tunnel
    pipeline = _build_pipeline()
    repository = pipeline.repository

    # 벡터 검색 객체 생성
    # 변경: 기사·브리핑 검색과 합치기를 하는 객체 생성 (안에서 VectorSearchManager를 만듦)
    vector_search_manager = EvidenceSearchManager(model)

    # ──────────────── 서버 실행 및 ngrok 터널링 ────────────────
    # 셀을 다시 실행했을 때 이전 서버가 남아 있으면 종료시켜 포트 충돌을 막는다
    _prev = globals().get("server")
    if _prev is not None:
        _prev.should_exit = True
        time.sleep(1)

    # uvicorn 서버를 만들고 별도 스레드에서 실행 (메인 스레드는 GPU 워커용으로 비워둠)
    server = uvicorn.Server(uvicorn.Config(app, host="0.0.0.0", port=8000, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()

    # 설정 파일(ngrok.yml)에 저장하지 않고, 실행할 때 .env의 토큰을 바로 넘긴다
    conf.get_default().auth_token = os.getenv("NGROK_TOKEN")

    for t in ngrok.get_tunnels():                            # 기존 터널이 있으면 모두 닫고 새로 연결
        ngrok.disconnect(t.public_url)
    tunnel = ngrok.connect(8000)                             # 8000 포트를 외부 공개 URL로 연결
    print("접속 주소:", tunnel.public_url)
    print("서버 실행 중입니다. 이 셀은 계속 실행 상태로 두세요. 종료하려면 셀의 ■ 중지 버튼을 누르세요.")

    # GPU 작업(임베딩·vLLM 생성)은 모델을 적재한 메인 스레드에서 처리합니다.
    # vLLM이 프로세스 안에서 실행 중이라(멀티프로세싱 꺼짐) 다른 스레드에서 호출하면 CUDA 오류가 날 수 있습니다.
    try:
        _worker(_job_queue)          # 여기서 블로킹: 셀이 계속 실행 상태로 유지됨
    except KeyboardInterrupt:        # ■ 중지 버튼을 누르면 정상 종료 경로로 진입
        pass
    finally:
        server.should_exit = True    # uvicorn 서버 종료 신호
        try:
            ngrok.disconnect(tunnel.public_url)   # 터널 해제
        except Exception:
            pass
        print("서버를 종료했습니다.")
