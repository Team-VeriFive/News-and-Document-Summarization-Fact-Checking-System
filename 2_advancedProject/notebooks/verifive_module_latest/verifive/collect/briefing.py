# 정부 브리핑(korea.kr) 수집·저장: 사이트맵 → 추출·정제·검증 (CELL 5, 8) → 청킹·임베딩 → press_briefings 저장
from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
import csv
import html as htmlmod
import json
import re
import time
import traceback
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import numpy as np
import requests
from bs4 import BeautifulSoup

from ..article import Article
from ..database import DEV_DATABASE
# 설정 ID는 check_config_ids()가 나중에 채우므로 embedder.CHUNK_CONFIG_ID처럼 모듈 이름을 붙여 읽습니다.
from ..embedding import (embedder, create_model, init_configs_from_model, check_config_ids,
                         CHUNK_CONFIG, EMBEDDING_CONFIG, ArticleChunker, ChunkEmbedder)
from .clean import _apply_cleaning, validate_record_object
from .config import (HEADERS, KOREA_BODY_SELECTOR, KOREA_HEADER_SELECTOR, KOREA_REQUEST_INTERVAL,
                     KOREA_SITEMAP_URL, KOREA_URL_KEYWORD)
from .naver import _fetch_html, _meta


# ──────────────── 브리핑 수집 ────────────────
_KOREA_DATE = re.compile(r"^(\d{4})\.(\d{2})\.(\d{2})$")
_KOREA_HEADER_NOISE = ("본문듣기", "공유", "부처별 뉴스 이동", "목록")
# korea.kr 에서 정부 브리핑 자료 추출해오기.
def extract_from_korea_briefing(url: str) -> Article:
    """정책브리핑 브리핑 URL 한 건 → Article (제목·작성일·발표자·정제 본문)"""
    art = Article(url=url, doc_type="gov_briefing")
    try:
        page = _fetch_html(url)
    except Exception as e:
        art.warnings.append(f"페이지 가져오기 실패: {e}")
        return art
    soup = BeautifulSoup(page, "lxml")
    node = soup.select_one(KOREA_BODY_SELECTOR)
    if not node:
        art.warnings.append("본문 영역을 찾지 못했습니다: korea.kr 페이지 구조 변경일 수 있습니다.")
        return art
    for junk in node.select("script, style"):
        junk.decompose()
    body = node.get_text("\n", strip=True)
    art.title = _meta(soup, "og:title", "twitter:title") or (soup.title.string if soup.title else None)
    if art.title:
        art.title = " ".join(htmlmod.unescape(art.title).split())     # &middot; &quot; 같은 HTML 기호를 일반 문자로, 공백 정리
    header = soup.select_one(KOREA_HEADER_SELECTOR)
    strings = list(header.stripped_strings) if header else []
    m = _KOREA_DATE.match(strings[0]) if strings else None
    art.published_at = f"{m[1]}-{m[2]}-{m[3]}" if m else None     # 2026.11.11 → 2026-11-11
    art.press = strings[1] if len(strings) > 1 and strings[1] not in _KOREA_HEADER_NOISE else None
    if art.press:
        art.press = " ".join(art.press.split())
    _apply_cleaning(art, body)
    for ok, msg in [(art.published_at, "작성일 추출 실패"), (art.press, "발표자·부처 추출 실패")]:
        if not ok:
            art.warnings.append(msg)
    return art


def list_korea_briefing_urls(limit=300, xml=None):
    """사이트맵에서 브리핑 URL을 최신순으로 limit개 뽑는다. 하나도 못 찾으면 오류."""
    xml = xml or requests.get(KOREA_SITEMAP_URL, headers=HEADERS, timeout=30).text
    items = []
    for block in re.findall(r"<url\b[^>]*>(.*?)</url>", xml, flags=re.DOTALL):
        loc = re.search(r"<loc>\s*(.*?)\s*</loc>", block, flags=re.DOTALL)
        mod = re.search(r"<lastmod>\s*(.*?)\s*</lastmod>", block, flags=re.DOTALL)
        if loc:
            items.append((loc.group(1), mod.group(1) if mod else ""))
    if not items:   # <url> 블록이 없는 형태면 <loc>만이라도 전부 사용
        items = [(u.strip(), "") for u in re.findall(r"<loc>(.*?)</loc>", xml, flags=re.DOTALL)]
    items = [(u, d) for u, d in items if KOREA_URL_KEYWORD in u]
    items.sort(key=lambda x: x[1], reverse=True)
    urls = list(dict.fromkeys(u for u, _ in items))[:limit]
    if not urls:
        raise RuntimeError("브리핑 URL을 하나도 찾지 못했습니다. 사이트맵 구조나 KOREA_URL_KEYWORD를 확인하세요.")
    return urls

def collect_korea_briefings(limit=300, known_urls=(), interval=KOREA_REQUEST_INTERVAL):
    """브리핑을 limit건까지 수집해 (채택 목록, 제외 목록[(url, 사유)])로 반환한다."""
    known, kept, skipped = set(known_urls), [], []
    for url in list_korea_briefing_urls(limit):
        if url in known:
            continue
        known.add(url)
        art = extract_from_korea_briefing(url)
        time.sleep(interval)
        errors = validate_record_object(art)["errors"]
        if errors:
            skipped.append((url, "; ".join(errors + art.warnings)))
        else:
            kept.append(art)
    return kept, skipped

def save_articles_csv(articles, path):
    cols = ["url", "title", "published_at", "press", "doc_type", "body"]
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for a in articles:
            w.writerow([getattr(a, c) for c in cols])


# ──────────────── 브리핑 DB 저장·갱신 ────────────────
# 정부 브리핑 수집 함수 (DEV_DATABASE 개발자 계정 사용)

KST = ZoneInfo("Asia/Seoul")          # Colab 시계는 UTC라서 꼭 지정
STATE_PATH = Path("/content/drive/MyDrive/gov_briefing_state.json")  # 시작 글번호·실패 횟수
MAX_TRY = 3                           # 본문 검증에 이 횟수만큼 실패하면 포기

def news_id(url):
    m = re.search(r"newsId=(\d+)", url)
    return int(m.group(1)) if m else 0

def saved_briefing_ids():
    """press_briefings DB에 청크와 임베딩까지 저장된 브리핑의 글번호"""
    with DEV_DATABASE.connect() as conn, conn.cursor() as cur:
        cur.execute("""
            SELECT t.url FROM press_briefings.transcripts t
            JOIN press_briefings.chunks c ON c.transcript_id = t.transcript_id AND c.config_id = %s
            JOIN press_briefings.embeddings e ON e.chunk_id = c.chunk_id AND e.model_id = %s
            WHERE t.url LIKE %s
            GROUP BY t.url
        """, (embedder.CHUNK_CONFIG_ID, embedder.EMBEDDING_MODEL_ID, "%policyBriefingView%"))
        return {news_id(r[0]) for r in cur.fetchall()}

def save_press_briefing(art, chunks, embeddings):
    """개발자 계정(DEV_DATABASE)으로 press_briefings 스키마에 직접 저장"""
    transcript_id = str(uuid.uuid4())
    pub_at = getattr(art, "published_at", None) or datetime.now(KST)
    press_name = getattr(art, "press", None) or getattr(art, "source", None) or "대한민국 정책브리핑"
    cleaned_text = art.body                              

    with DEV_DATABASE.connect() as conn, conn.cursor() as cur:
        # 1. transcripts 저장
        cur.execute("""
            INSERT INTO press_briefings.transcripts
                (transcript_id, url, title, press, published_at, cleaned_text)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (transcript_id, art.url, art.title, press_name, pub_at, cleaned_text))

        # 2. chunks & embeddings 저장
        for ch, emb in zip(chunks, embeddings):
            chunk_id = str(uuid.uuid4())
            ch_text = ch["text"]                           
            ch_idx = ch["chunk_index"]                     
            tok_cnt = ch["token_count"]                   

            cur.execute("""
                INSERT INTO press_briefings.chunks
                    (chunk_id, transcript_id, config_id, chunk_index, chunk_text, token_count)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (chunk_id, transcript_id, embedder.CHUNK_CONFIG_ID, ch_idx, ch_text, tok_cnt))

            vec = np.asarray(emb, dtype="float32")
            dim = int(vec.shape[0])
            etok_cnt = ch["embedding_token_count"]         

            cur.execute("""
                INSERT INTO press_briefings.embeddings
                    (embedding_id, chunk_id, model_id, dimension, embedding, embedding_token_count)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, (str(uuid.uuid4()), chunk_id, embedder.EMBEDDING_MODEL_ID, dim, vec.tolist(), etok_cnt))

        conn.commit()

# 변경: 전역 pipeline 대신 인자로 받습니다. (pipeline.chunker와 pipeline.embedder만 사용)
def run_update(pipeline, trigger="수동"):
    saved = saved_briefing_ids()
    if STATE_PATH.exists():
        state = json.loads(STATE_PATH.read_text())
    else:   # 최초 1회: DB의 가장 최신 글번호를 기준점으로 고정 (그보다 과거 글은 받지 않음)
        if not saved:
            raise RuntimeError("DB에서 저장된 정부 브리핑을 찾지 못했습니다. 접속 정보와 설정을 확인하세요.")
        state = {"start": max(saved), "fail": {}}
        STATE_PATH.write_text(json.dumps(state))

    todo = [u for u in list_korea_briefing_urls(limit=100000)
            if news_id(u) > state["start"] and news_id(u) not in saved
            and state["fail"].get(str(news_id(u)), 0) < MAX_TRY]
    added = 0
    for url in todo:
        try:
            art = extract_from_korea_briefing(url)
            time.sleep(KOREA_REQUEST_INTERVAL)
            if any(w.startswith("페이지 가져오기 실패") for w in art.warnings):
                continue                      # 다음 실행 때 재시도
            if validate_record_object(art)["errors"]:
                key = str(news_id(url))       # 본문이 늦게 올라올 수 있어 몇 번 더 시도
                state["fail"][key] = state["fail"].get(key, 0) + 1
                STATE_PATH.write_text(json.dumps(state))
                continue
            chunks = pipeline.chunker.chunk([art])
            embeddings, _ = pipeline.embedder.embed(chunks)
            save_press_briefing(art, chunks, embeddings)
            added += 1
        except Exception:
            traceback.print_exc()             # 한 건이 실패해도 나머지는 진행
    print(f"[{datetime.now(KST):%m-%d %H:%M} {trigger}] 새 글 후보 {len(todo)}건 → press_briefings 저장 {added}건")

def seconds_until_9():
    now = datetime.now(KST)
    nxt = now.replace(hour=9, minute=0, second=0, microsecond=0)
    if nxt <= now:
        nxt += timedelta(days=1)
    return (nxt - now).total_seconds()

# 변경: 서버의 작업 큐를 전역 대신 인자로 받습니다.
# ※ 지금 service/server.py의 _worker는 "update"를 처리하지 못합니다. 처리 코드를 넣기 전에는 켜지 마세요.
def scheduler(stop, job_queue):
    while not stop.wait(seconds_until_9()):
        job_queue.put("update")    # 여기서는 요청만 넣고, 실제 작업은 메인 스레드가 처리


# 함수 실행 부분
# 최신 정부 브리핑만 수집해 임베딩 → Neon DB 저장 (한 번 실행하고 다음 셀로 넘어감)

def update_briefings(model=None):
    """최신 정부 브리핑을 한 번 수집해 저장한다. run.ipynb에서 run_server() 전에 호출한다."""
    # 변경: 전역 model 대신 인자로 받습니다. 없으면 새로 만들고, 함수가 끝나면 해제됩니다.
    #       (서버는 run_server()에서 모델을 따로 만듭니다)
    if model is None:
        model = create_model()            # (기존) 아래 UI 셀에서도 이 모델을 그대로 사용
    init_configs_from_model(model, CHUNK_CONFIG, EMBEDDING_CONFIG)
    check_config_ids()
    pipeline = SimpleNamespace(chunker=ArticleChunker(model, config=CHUNK_CONFIG),
                               embedder=ChunkEmbedder(model, config=EMBEDDING_CONFIG))
    try:
        run_update(pipeline, "모두 실행")
    except Exception:
        traceback.print_exc()             # 수집이 실패해도 UI는 실행되도록


# 독자 서버 가정 하에 스케줄러로 매일 9시에 정기적으로 최신 브리핑 수집
# (서버 배포용: apscheduler 설치 필요, STATE_PATH를 서버 경로로 변경)

# import traceback
# from types import SimpleNamespace
# from zoneinfo import ZoneInfo
# from apscheduler.schedulers.blocking import BlockingScheduler
# from apscheduler.triggers.cron import CronTrigger

# def prepare_pipeline():
#     """수집에 필요한 모델과 청킹·임베딩 도구를 준비 (모델은 최초 1회만 생성)"""
#     global model, pipeline
#     if globals().get("model") is None:
#         model = create_model()
#     init_configs_from_model(model, CHUNK_CONFIG, EMBEDDING_CONFIG)
#     check_config_ids()
#     pipeline = SimpleNamespace(
#         chunker=ArticleChunker(model, config=CHUNK_CONFIG),
#         embedder=ChunkEmbedder(model, config=EMBEDDING_CONFIG))

# def scheduled_briefing_job():
#     """매일 정해진 시각에 실행되는 단일 작업 단위"""
#     print("[스케줄러] 정기 브리핑 수집 작업을 시작합니다.")
#     try:
#         # 1. 모델과 청킹·임베딩 도구 준비
#         prepare_pipeline()
#         # 2. DB에 없는 새 브리핑만 수집 및 임베딩 저장
#         run_update("9시 자동")
#     except Exception:
#         # 에러가 발생해도 스케줄러 자체는 죽지 않고 로그만 남김
#         print("[스케줄러] 작업 중 오류가 발생했습니다:")
#         traceback.print_exc()
#     finally:
#         print("[스케줄러] 작업을 종료하고 다음 실행 시각까지 대기합니다.")

# def start_scheduler():
#     # 타임존을 한국 표준시(KST)로 명확히 고정
#     kst = ZoneInfo("Asia/Seoul")
#     scheduler = BlockingScheduler(timezone=kst)

#     # 매일 09:00 정각에 실행 (이전 작업이 안 끝났으면 중복 실행 방지: max_instances=1)
#     scheduler.add_job(
#         scheduled_briefing_job,
#         trigger=CronTrigger(hour=9, minute=0, timezone=kst),
#         id="daily_gov_briefing_update",
#         max_instances=1,
#         misfire_grace_time=3600  # 1시간 이내 지연 시 즉시 보완 실행
#     )

#     print("정부 브리핑 자동 수집 스케줄러가 등록되었습니다. (매일 KST 09:00 실행)")
#     try:
#         scheduler.start()
#     except (KeyboardInterrupt, SystemExit):
#         print("스케줄러가 안전하게 종료되었습니다.")

# 독자 서버 운영 시 실행 진입점 (코랩에서는 주석 처리 유지)
# if __name__ == "__main__":
#     start_scheduler()
