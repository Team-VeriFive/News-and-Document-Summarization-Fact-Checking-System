# 측정용: 검색 속도 재측정 (제출 전 삭제)
# 전제: cell 23(UI 구현부)까지 실행해 model, np, VectorSearchManager가 있어야 합니다.
# 한 번 실행하면 아래 순서로 모두 측정합니다. 약 19분 걸립니다.
#   캐시 빔: 6분 기다려 DB가 꺼진 뒤 측정, 쿼리마다 따로 4번 (briefing_old, briefing_hnsw, article_old, article_hnsw)
#   캐시 참: 네 쿼리를 한 번씩 돌려 캐시를 채운 뒤 각각 1회 측정
#   연결 풀: 같은 HNSW 쿼리로 새 연결과 연결 풀의 함수 전체 시간을 1회씩 측정
# 실행 중에는 UI나 다른 셀로 DB를 쓰지 않습니다.
import os, time
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo
import psycopg
from pgvector.psycopg import register_vector

MEASURE_QUESTION = "2026년 11월 고용동향에서 취업자 수가 늘었어?"
BRIEFING_K, ARTICLE_K = 4, 8   # 서비스 측정과 같은 개수 (브리핑 4, 기사 8)
WAIT_SECONDS = 6 * 60          # DB가 꺼지기를 기다리는 시간 (12-21 기록: 마지막 사용 후 5분 31초에 꺼짐)
COLD_STEPS = ["briefing_old", "briefing_hnsw", "article_old", "article_hnsw"]

# 서비스 쿼리와 같은 열을 가져옵니다.
SQL = {
    # 변경 전 브리핑 쿼리 (search_briefings()의 변경 전 SQL)
    "briefing_old": """
        SELECT c.chunk_id, t.url, c.chunk_index, c.chunk_text, c.token_count,
               e.embedding_token_count, t.title, t.press, t.published_at,
               -(e.embedding <#> %s) AS score
        FROM press_briefings.embeddings e
        JOIN press_briefings.chunks c ON c.chunk_id = e.chunk_id
        JOIN press_briefings.transcripts t ON t.transcript_id = c.transcript_id
        ORDER BY score DESC, c.chunk_id LIMIT %s
    """,
    # 현재 브리핑 쿼리 (search_briefings())
    "briefing_hnsw": """
        WITH nearest AS MATERIALIZED (
            SELECT e.chunk_id, e.embedding_token_count,
                   -(e.embedding::vector(1024) <#> %s) AS score
            FROM press_briefings.embeddings e
            ORDER BY e.embedding::vector(1024) <#> %s
            LIMIT %s
        )
        SELECT c.chunk_id, t.url, c.chunk_index, c.chunk_text, c.token_count,
               n.embedding_token_count, t.title, t.press, t.published_at, n.score
        FROM nearest n
        JOIN press_briefings.chunks c ON c.chunk_id = n.chunk_id
        JOIN press_briefings.transcripts t ON t.transcript_id = c.transcript_id
        ORDER BY n.score DESC, c.chunk_id
    """,
    # 변경 전 기사 쿼리 (search()의 정확 검색 SQL, 기사 목록 조건 없음)
    "article_old": """
        SELECT c.chunk_id, a.url, c.chunk_index, c.chunk_text, c.token_count,
               e.embedding_token_count, a.title, a.press, a.published_at,
               -(e.embedding <#> %s) AS score
        FROM news.embeddings e
        JOIN news.chunks c ON c.chunk_id = e.chunk_id
        JOIN news.articles a ON a.article_id = c.article_id
        ORDER BY score DESC, c.chunk_id LIMIT %s
    """,
    # 현재 기사 쿼리 (search(), article_ids=None)
    "article_hnsw": """
        WITH nearest AS MATERIALIZED (
            SELECT e.chunk_id, e.embedding_token_count,
                   -(e.embedding::vector(1024) <#> %s) AS score
            FROM news.embeddings e
            ORDER BY e.embedding::vector(1024) <#> %s
            LIMIT %s
        )
        SELECT c.chunk_id, a.url, c.chunk_index, c.chunk_text, c.token_count,
               n.embedding_token_count, a.title, a.press, a.published_at, n.score
        FROM nearest n
        JOIN news.chunks c ON c.chunk_id = n.chunk_id
        JOIN news.articles a ON a.article_id = c.article_id
        ORDER BY n.score DESC, c.chunk_id
    """,
}

def _ms(start):
    return (time.perf_counter() - start) * 1000

def _now():
    return datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S")

def _params(name, q):
    k = BRIEFING_K if name.startswith("briefing") else ARTICLE_K
    return [q, k] if name.endswith("_old") else [q, q, k]

@contextmanager
def _new_connect():
    # 연결 풀 전의 DatabaseConnectionManager.connect()와 같은 동작: 매번 새 연결, 끝나면 commit 후 닫기
    with psycopg.connect(host=os.getenv("DB_HOST"), dbname=os.getenv("DB_NAME"),
                         user=os.getenv("DB_SERVICE_USER"), password=os.getenv("DB_SERVICE_PASSWORD"),
                         sslmode="require") as conn:
        register_vector(conn)
        yield conn

def _explain(cur, name, q):
    # 한 번 실행으로 DB 안 시간, 실행 계획, 읽은 블록, Colab에서 잰 시간을 함께 기록
    # Colab 시간에는 결과 행을 받는 시간이 들어 있지 않습니다 (EXPLAIN은 결과 행을 돌려주지 않음)
    start = time.perf_counter()
    cur.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + SQL[name], _params(name, q))
    plan = cur.fetchone()[0][0]
    colab_ms = _ms(start)
    scans = []
    def walk(node):
        if node.get("Relation Name") == "embeddings":
            scans.append(node["Node Type"] + (f"({node['Index Name']})" if node.get("Index Name") else ""))
        for child in node.get("Plans", []):
            walk(child)
    walk(plan["Plan"])
    root = plan["Plan"]
    print(f"  {name:14s} DB 안 {plan['Execution Time']:9.1f}ms | Colab {colab_ms:9.1f}ms | "
          f"캐시 {root['Shared Hit Blocks']:6d}블록 / 저장소 {root['Shared Read Blocks']:6d}블록 | {', '.join(scans)}")

def _search_new_connection(kind, k):
    # search_briefings() / search(article_ids=None)와 같은 흐름. 연결만 _new_connect()로 바꿈
    query_embedding = model.encode([MEASURE_QUESTION.strip()], convert_to_numpy=True, show_progress_bar=False).astype("float32")
    norm = np.linalg.norm(query_embedding)
    if norm:
        query_embedding /= norm
    with _new_connect() as conn, conn.cursor() as cur:
        cur.execute(SQL[f"{kind}_hnsw"], [query_embedding[0], query_embedding[0], k])
        rows = cur.fetchall()
    results = []
    for chunk_id, url, number, text, tokens, embedding_tokens, title, press, published_at, score in rows:
        metadata = {"title": title, "url": url, "press": press,
                    "published_at": published_at.astimezone(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S") if published_at is not None else None}
        results.append({**metadata, "chunk_id": str(chunk_id), "article_id": url,
                        "chunk_index": number, "text": text, "token_count": tokens,
                        "embedding_token_count": embedding_tokens, "metadata": metadata,
                        "score": float(score), "retrieval_group": "related", "source_type": "related"})
    return results

def _measure_cold(name, q):
    start = time.perf_counter()
    with _new_connect() as conn, conn.cursor() as cur:
        # DB가 꺼져 있었으면 켜지느라 몇 초 걸립니다. 짧으면 안 꺼졌던 것이라 다시 재야 합니다.
        print(f"  연결 (DB가 켜지는 시간 포함, 참고용): {_ms(start):.1f}ms")
        _explain(cur, name, q)

def _measure_warm(q):
    with _new_connect() as conn, conn.cursor() as cur:
        for name in SQL:                       # 네 쿼리로 캐시 채우기
            cur.execute(SQL[name], _params(name, q))
            cur.fetchall()
        for name in SQL:                       # 각각 1회 측정
            _explain(cur, name, q)

def _measure_pool():
    vector = VectorSearchManager(model)
    # 준비: 연결 풀과 연결을 열고 캐시를 채움 (측정에서 제외)
    vector.search_briefings(MEASURE_QUESTION, top_k=BRIEFING_K, min_score=0.0)
    vector.search(MEASURE_QUESTION, None, ARTICLE_K, 0.0)
    _search_new_connection("briefing", BRIEFING_K)
    _search_new_connection("article", ARTICLE_K)

    for kind, k, pool_fn in (
        ("briefing", BRIEFING_K, lambda: vector.search_briefings(MEASURE_QUESTION, top_k=BRIEFING_K, min_score=0.0)),
        ("article", ARTICLE_K, lambda: vector.search(MEASURE_QUESTION, None, ARTICLE_K, 0.0)),
    ):
        start = time.perf_counter()
        new_hits = _search_new_connection(kind, k)
        new_ms = _ms(start)
        start = time.perf_counter()
        pool_hits = pool_fn()
        pool_ms = _ms(start)
        same = [h["chunk_id"] for h in new_hits] == [h["chunk_id"] for h in pool_hits]
        print(f"  {kind:8s} 새 연결 {new_ms:8.1f}ms | 연결 풀 {pool_ms:8.1f}ms | 결과 같음: {same}")

# 질문 임베딩 (DB를 쓰지 않음)
q = model.encode([MEASURE_QUESTION.strip()], convert_to_numpy=True, show_progress_bar=False).astype("float32")[0]
q /= np.linalg.norm(q)

for i, name in enumerate(COLD_STEPS, 1):
    # 첫 측정 전 대기는 DB가 이미 꺼져 있으면 필요 없습니다.
    if i > 1:
        print(f"[{_now()}] {WAIT_SECONDS // 60}분 대기 (DB가 꺼지기를 기다림)")
        time.sleep(WAIT_SECONDS)
    print(f"[{_now()}] 캐시 빔 {i}/{len(COLD_STEPS)}")
    _measure_cold(name, q)

print(f"[{_now()}] 캐시 참")
_measure_warm(q)

print(f"[{_now()}] 연결 풀")
_measure_pool()
