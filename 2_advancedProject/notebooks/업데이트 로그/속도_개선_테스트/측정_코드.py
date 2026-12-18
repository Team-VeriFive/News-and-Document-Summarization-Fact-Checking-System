# 측정 코드 — 서비스 노트북 '진짜_최종_제출(서비스배포용).ipynb'의 측정 셀을 그대로 옮긴 것
# 노트북에서 cell 23(UI 구현부)까지 실행한 뒤 같은 런타임에서 실행합니다.
# 노트북 전역 model, np, DATABASE, VectorSearchManager를 사용하므로 이 파일만 따로 실행할 수는 없습니다.
# 결과와 분석: 같은 폴더의 속도_개선_결과.md

# 측정용: HNSW 인덱스 적용 후 검색 시간 측정 (제출 전 삭제)
# - 전제: cell 23(UI 구현부)까지 실행해 model, DATABASE, VectorSearchManager가 있어야 합니다.
# - DB가 꺼진 상태(첫 검색)를 재려면 DB를 5분 이상 쓰지 않은 뒤 이 셀을 실행합니다.
# - 순서가 중요합니다: ① 연결 → ② 새 쿼리 → ③ 기존 쿼리 (기존 쿼리가 캐시를 먼저 채우지 않도록)
import time

MEASURE_QUESTION = "2026년 11월 고용동향에서 취업자 수가 늘었어?"   # 측정할 질문
MEASURE_REPEAT = 3                                                   # 같은 쿼리를 반복할 횟수

# 기존 쿼리 (인덱스 미사용, 전체 읽기)
_OLD_BRIEFING_SQL = """
    SELECT c.chunk_id, -(e.embedding <#> %s) AS score
    FROM press_briefings.embeddings e
    JOIN press_briefings.chunks c ON c.chunk_id = e.chunk_id
    JOIN press_briefings.transcripts t ON t.transcript_id = c.transcript_id
    ORDER BY score DESC, c.chunk_id LIMIT %s
"""
# 새 쿼리 (HNSW 인덱스 사용) — search_briefings()와 같은 모양
_NEW_BRIEFING_SQL = """
    WITH nearest AS MATERIALIZED (
        SELECT e.chunk_id, -(e.embedding::vector(1024) <#> %s) AS score
        FROM press_briefings.embeddings e
        ORDER BY e.embedding::vector(1024) <#> %s
        LIMIT %s
    )
    SELECT c.chunk_id, n.score
    FROM nearest n
    JOIN press_briefings.chunks c ON c.chunk_id = n.chunk_id
    JOIN press_briefings.transcripts t ON t.transcript_id = c.transcript_id
    ORDER BY n.score DESC, c.chunk_id
"""

def _ms(start):
    return (time.perf_counter() - start) * 1000

# 질문 임베딩 (검색 코드와 같은 방식)
start = time.perf_counter()
q = model.encode([MEASURE_QUESTION.strip()], convert_to_numpy=True, show_progress_bar=False).astype("float32")[0]
q /= np.linalg.norm(q)
print(f"질문 임베딩: {_ms(start):.1f}ms")

# ① DB 연결 (꺼져 있었다면 켜지는 시간 포함)
for i in range(2):
    start = time.perf_counter()
    with DATABASE.connect() as conn, conn.cursor() as cur:
        cur.execute("SELECT 1")
    print(f"① DB 연결 {i + 1}회차: {_ms(start):.1f}ms")

# ② 새 쿼리 → ③ 기존 쿼리 (연결 한 번 안에서 쿼리 시간만 측정)
with DATABASE.connect() as conn, conn.cursor() as cur:
    for label, sql, params in (("② 새 쿼리(HNSW)", _NEW_BRIEFING_SQL, [q, q, 4]),
                               ("③ 기존 쿼리(전체 읽기)", _OLD_BRIEFING_SQL, [q, 4])):
        for i in range(MEASURE_REPEAT):
            start = time.perf_counter()
            cur.execute(sql, params)
            rows = cur.fetchall()
            print(f"{label} {i + 1}회차: {_ms(start):.1f}ms")
        print(f"   결과 청크: {[str(r[0])[:8] for r in rows]}")

# ④ 실제 검색 메서드 전체 시간 (연결·임베딩·쿼리 포함)
measure_vector = VectorSearchManager(model)
for i in range(MEASURE_REPEAT):
    start = time.perf_counter()
    measure_vector.search_briefings(MEASURE_QUESTION, top_k=4, min_score=0.0)
    t_brief = _ms(start)
    start = time.perf_counter()
    measure_vector.search(MEASURE_QUESTION, None, 8, 0.0)
    print(f"④ search_briefings {t_brief:.1f}ms / search {_ms(start):.1f}ms ({i + 1}회차)")
