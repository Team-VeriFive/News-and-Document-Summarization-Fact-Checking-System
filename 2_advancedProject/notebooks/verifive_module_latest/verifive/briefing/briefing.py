# 정부 브리핑 수집 함수 (DEV_DATABASE 개발자 계정 사용)
import json, re, threading, time, traceback, uuid
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
from types import SimpleNamespace        # 셀 39(함수 실행 부분)에서 사용

from ..collect import (KOREA_REQUEST_INTERVAL, extract_from_korea_briefing, list_korea_briefing_urls,
                       validate_record_object)
from ..database import DEV_DATABASE
from ..embedding import (create_model, init_configs_from_model, check_config_ids,
                         CHUNK_CONFIG, EMBEDDING_CONFIG, ArticleChunker, ChunkEmbedder)
# 설정 ID(CHUNK_CONFIG_ID, EMBEDDING_MODEL_ID)는 check_config_ids()가 나중에 채우므로 모듈 이름을 붙여 읽습니다. (storage/store.py와 같음)
from ..embedding import embedder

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

def run_update(trigger="수동"):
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

def scheduler(stop):
    # 작업 큐(_job_queue)는 서버 파일(service/server.py)에 있습니다. 서버 파일 전체를 미리 불러오지 않도록 여기서 import합니다.
    from ..service.server import _job_queue
    while not stop.wait(seconds_until_9()):
        _job_queue.put("update")    # 여기서는 요청만 넣고, 실제 작업은 메인 스레드가 처리


# 함수 실행 부분
# 최신 정부 브리핑만 수집해 임베딩 → Neon DB 저장 (한 번 실행하고 다음 셀로 넘어감)
# 노트북에서는 셀을 실행하면 바로 돌던 코드입니다. import만으로 수집이 시작되지 않도록 함수 안에 두고, run.ipynb에서 호출합니다.

# 셀 39가 채우는 전역. run_update()가 pipeline을 읽습니다.
model = None
pipeline = None


def run_briefing_update():
    """셀 39의 실행문. run.ipynb에서 서버 실행 전에 한 번 호출한다."""
    global model, pipeline
    if globals().get("model") is None:
        model = create_model()            # 아래 UI 셀에서도 이 모델을 그대로 사용
    init_configs_from_model(model, CHUNK_CONFIG, EMBEDDING_CONFIG)
    check_config_ids()
    pipeline = SimpleNamespace(chunker=ArticleChunker(model, config=CHUNK_CONFIG),
                               embedder=ChunkEmbedder(model, config=EMBEDDING_CONFIG))
    try:
        run_update("모두 실행")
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
