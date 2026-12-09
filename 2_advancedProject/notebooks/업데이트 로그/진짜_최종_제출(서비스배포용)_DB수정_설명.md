# VeriFive — 원본 기준 DB 전환 수정 코드

기준 파일: `진짜_최종_제출(서비스배포용) (5).ipynb` (35개 셀). 이전 수정본을 기반으로 삼지 않았습니다. 기존에 확정한 DB 연결 클래스와 DB 컬럼·설정 ID만 참조했습니다. 아래 번호는 원본의 CELL 표기입니다. 전체 노트북이 아니라 교체할 코드와 삭제 지시만 제공합니다.

- 짧은 변경은 지정된 줄/호출 블록만, 함수 변경은 해당 함수 전체, 저장·불러오기 클래스는 셀 전체를 교체합니다. CELL 21은 저장소 클래스 영역만 교체합니다.
- RAG 검색은 신규 기사 저장 후 질문 대상 URL에 대해 `search_db()`를 한 번 호출합니다. DB 전용 비교도 `search_db()`로 스냅샷 범위를 검색합니다. `search()`는 독립 FAISS 메모리 검색용으로 유지합니다. 검색 결과 병합은 없습니다.
- CELL 12는 원본 그대로 유지합니다. `VectorLoadManager`는 명시적인 수동 호출용이며 자동 호출하지 않습니다.
- **위치 정정:** 기존 DB 연결 코드의 위치(CELL 10과 CELL 11 사이의 독립 셀)를 유지합니다. `DatabaseConnectionManager`와 `DATABASE`는 기존 연결 셀 그대로 사용합니다. 원본에는 연결 셀이 없으므로 그 위치에만 삽입합니다. 이미 연결 셀이 있다면 새로 만들지 마십시오. 설정 ID는 기존 DB 코드와 같이 CELL 10에 둡니다.
- 아래의 위치는 원본 CELL 이름, 함수명 및 기존 코드 문자열로 찾습니다. 앞선 수정으로 코드 길이가 변해도 동일한 위치를 찾을 수 있습니다.
- 이전 안내를 이미 적용했다면 CELL 2에 옮겨 놓았던 DB 연결 블록을 기존 독립 셀로 되돌리고, 설정 ID 두 줄은 CELL 10에 둡니다. 중복 정의하지 않습니다. 이번 정정은 위치와 교체 안내만 수정하며 기존 수정안의 저장·검색 알고리즘은 변경하지 않습니다.

### CELL 1 — `%pip install -q -c /tmp/keep.txt`로 시작하는 설치 명령 교체

```python
# 변경: FAISS 유지, PostgreSQL 연결 및 vector 자료형 어댑터 추가.
%pip install -q -c /tmp/keep.txt beautifulsoup4 lxml pandas sentence-transformers faiss-cpu vllm transformers tokenizers huggingface-hub nvidia-cutlass-dsl cuda-python pyngrok fastapi uvicorn "psycopg[binary]" pgvector
```

### CELL 2 — `# CELL 2. import·환경 설정·드라이브 마운트·공통 데이터 클래스(Article) 정의` 주석 교체

```python
# CELL 2. import·환경 설정·공통 데이터 클래스(Article) 정의
```

### CELL 2 — `from google.colab import userdata, drive`로 시작하는 import 문 교체

```python
from google.colab import userdata        # 변경: Drive 마운트 대신 Colab 보안 비밀만 사용
```

### CELL 2 — Drive 마운트 삭제 (대체 코드 없음)

다음 주석과 호출을 삭제합니다. 여기에 DB 연결 코드를 넣지 않습니다.

```python
# Google Drive를 /content/drive 에 마운트 (아래 SAVE_DIR 폴더에 접근하기 위함)
drive.mount("/content/drive")
```

### CELL 2 — `SAVE_DIR` 정의 및 바로 위 설명 주석 삭제 (대체 코드 없음)

```python
# 청킹 결과·벡터 DB(인덱스·청크·설정 파일)를 저장할 Google Drive 폴더 경로
SAVE_DIR = "/content/drive/MyDrive/VeriFive (kt 생성형 AI 팀 프로젝트 공유 문서함)/chunking_vectorDB"
```

### CELL 10 앞 마크다운 — `## 청킹 - 임베딩 - 구글드라이브 마운트 - 벡터검색` 문구만 교체

```markdown
## 청킹 - 임베딩 - Neon DB 저장·조회 - 벡터검색
```

### CELL 10 — `create_model()` 함수 정의가 끝난 뒤, 셀 맨 아래에 추가

이미 설정값이 존재하면 추가하지 않습니다.

```python
# 변경: 기존 DB 서비스용 청킹·임베딩 설정을 사용합니다.
SERVICE_CONFIG_ID = 4
SERVICE_MODEL_ID = 3
```

### DB 연결 셀 — CELL 10 다음, CELL 11 이전의 기존 독립 셀 유지

`class DatabaseConnectionManager:` 및 `DATABASE = DatabaseConnectionManager(`가 있는 셀입니다. 기존 셀이 있으면 교체하거나 이동하지 않습니다. 원본 `(5).ipynb`에는 이 셀이 없으므로 없는 경우에만 아래 셀을 해당 위치에 삽입합니다. 기존 연결 코드와 동일합니다.

```python
import psycopg
from pgvector.psycopg import register_vector
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

class DatabaseConnectionManager:

    def __init__(self, host, dbname, user, password):
        self.__connection_info = {
            "host": host,
            "dbname": dbname,
            "user": user,
            "password": password,
            "sslmode": "require"
        }

    @contextmanager
    def connect(self):
        with psycopg.connect(**self.__connection_info) as conn:
            register_vector(conn)
            yield conn

DATABASE = DatabaseConnectionManager(
    host=userdata.get("DB_HOST"),
    dbname=userdata.get("DB_NAME"),
    user=userdata.get("DB_SERVICE_USER"),
    password=userdata.get("DB_SERVICE_PASSWORD")
)
```

### CELL 13 — 셀 전체 교체

```python
# CELL 13. VectorStoreManager — PostgreSQL 누적 저장
#
# *** 의존성 ***
# DATABASE (기존 DB 연결 셀), SERVICE_CONFIG_ID, SERVICE_MODEL_ID (CELL 10)
#
# - class VectorStoreManager
#   ➔ 기존 Drive 파일 저장을 Neon의 기사·청크·임베딩 테이블 저장으로 변경합니다.
#   ➔ 외부에서는 save()를 호출하고, SQL 저장 과정은 내부에서 처리합니다.
#   ➔ 파일 경로를 관리하던 __init__()은 필요하지 않아 제거합니다.
#
# - save(self, vector_store, embeddings, articles)
#   ➔ vector_store: CELL 12에서 생성한 신규 청크와 FAISS 인덱스입니다.
#   ➔ embeddings: 같은 청크 순서의 정규화된 float32 배열입니다.
#   ➔ articles: 정제 본문(Article.body)을 저장하기 위해 추가로 받습니다.
#   ➔ 기존 데이터는 유지하고, 현재 설정으로 저장 완료된 기사는 건너뜁니다.
#   ➔ PostgreSQL이 생성한 기사·청크 ID를 FK 연결에 사용합니다.
#   ➔ 기존 벡터 전체 불러오기, 인덱스 병합 및 누적 저장소 반환은 제거합니다.
#
# 저장 흐름: 신규 기사 → 청크 → 임베딩 저장(한 트랜잭션).
# FAISS 인덱스 파일이나 정제 전 본문(raw_body)은 DB에 저장하지 않습니다.

class VectorStoreManager:
    """공개 인터페이스: save(vector_store, embeddings, articles)."""

    def save(self, vector_store, embeddings, articles):
        # 기존과 동일하게 청크·벡터 순서와 크기를 확인합니다.
        chunks = vector_store["chunks"]
        if embeddings.shape != (len(chunks), vector_store["index"].d):
            raise ValueError("청크 수·벡터 수·차원이 일치해야 합니다.")

        # 변경: 기사 전체 정제 본문을 저장할 수 있도록 URL로 기사 객체를 연결합니다.
        article_map = {art.url: art for art in articles}
        grouped = {}
        for chunk, vector in zip(chunks, embeddings):
            grouped.setdefault(chunk["article_id"], []).append((chunk, vector))

        # 변경: 파일 읽기·병합·재작성 대신 DB에 신규 데이터만 저장합니다.
        with DATABASE.connect() as conn, conn.cursor() as cur:
            for url, group in grouped.items():
                art = article_map[url]
                # 변경: 네이버의 시간대 없는 발행 시각은 KST로 해석합니다.
                # None은 None으로 전달합니다. PostgreSQL timestamptz가 시점을 보존합니다.
                published_at = datetime.fromisoformat(art.published_at) if art.published_at else None
                if published_at is not None and published_at.tzinfo is None:
                    published_at = published_at.replace(tzinfo=ZoneInfo("Asia/Seoul"))

                # 동일 URL은 덮어쓰지 않습니다. 정제 본문만 저장합니다.
                cur.execute("""
                    INSERT INTO rag.articles (url, title, press, published_at, cleaned_text)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (url) DO NOTHING
                """, (url, art.title, art.press, published_at, art.body))
                cur.execute("SELECT article_id, cleaned_text FROM rag.articles WHERE url = %s", (url,))
                article_id, saved_body = cur.fetchone()

                # 변경: 현재 청킹·임베딩 설정의 저장 완료 여부만 확인합니다.
                # 기존 임베딩 자체는 조회하지 않습니다.
                cur.execute("""
                    SELECT COUNT(*), COUNT(e.embedding_id)
                    FROM rag.chunks c
                    LEFT JOIN rag.embeddings e ON e.chunk_id = c.chunk_id AND e.model_id = %s
                    WHERE c.article_id = %s AND c.config_id = %s
                """, (SERVICE_MODEL_ID, article_id, SERVICE_CONFIG_ID))
                total, embedded = cur.fetchone()
                if total and total == embedded:
                    continue
                # 같은 URL의 기존 정제 본문과 다른 내용으로 청크를 연결하면 안 됩니다.
                # 중복 기사 덮어쓰기 정책은 추가하지 않습니다.
                if saved_body != art.body:
                    raise ValueError(f"기존 정제 본문과 일치하지 않습니다: {url}")

                embedding_rows = []
                for chunk, vector in group:
                    # DB가 생성한 청크 ID를 사용합니다. 기존 조합은 재사용합니다.
                    cur.execute("""
                        INSERT INTO rag.chunks (article_id, config_id, chunk_index, chunk_text, token_count)
                        VALUES (%s, %s, %s, %s, %s)
                        ON CONFLICT (article_id, config_id, chunk_index) DO NOTHING
                    """, (article_id, SERVICE_CONFIG_ID, chunk["chunk_index"], chunk["text"], chunk["token_count"]))
                    cur.execute("""
                        SELECT chunk_id, chunk_text, token_count FROM rag.chunks
                        WHERE article_id = %s AND config_id = %s AND chunk_index = %s
                    """, (article_id, SERVICE_CONFIG_ID, chunk["chunk_index"]))
                    chunk_id, saved_text, saved_tokens = cur.fetchone()
                    if (saved_text, saved_tokens) != (chunk["text"], chunk["token_count"]):
                        raise ValueError(f"기존 청크와 일치하지 않습니다: {url}")
                    # pgvector 어댑터를 통해 원래 임베딩 배열을 저장합니다. 재임베딩하지 않습니다.
                    embedding_rows.append((chunk_id, SERVICE_MODEL_ID, len(vector), vector, chunk["embedding_token_count"]))

                cur.executemany("""
                    INSERT INTO rag.embeddings (chunk_id, model_id, dimension, embedding, embedding_token_count)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (chunk_id, model_id) DO NOTHING
                """, embedding_rows)
        # 변경: DB 저장만 담당하므로 누적 vector_store를 반환하지 않습니다.
```

### CELL 14 — 셀 전체 교체

```python
# CELL 14. VectorLoadManager — PostgreSQL 저장 데이터 불러오기 (수동 호출용)
#
# - class VectorLoadManager
#   ➔ Drive 파일 복원 대신 Neon에서 필요한 벡터·청크·메타데이터를 조회합니다.
#   ➔ 외부에서 load()를 명시적으로 호출할 때만 동작합니다.
#   ➔ 파일 경로를 관리하던 __init__()은 제거합니다.
#
# - load(self, article_ids=None)
#   ➔ article_ids: 기사 URL 목록. None이면 현재 설정의 전체 데이터, 빈 목록이면 빈 저장소입니다.
#   ➔ 저장된 벡터를 재임베딩하지 않고 FAISS IndexFlatIP에 복원합니다.
#   ➔ 기존과 같은 index, chunks, embedding_model, chunk_ids를 반환합니다.
#   ➔ 서버 초기화·신규 저장·RAG 검색에서는 이 클래스를 호출하지 않습니다.

class VectorLoadManager:
    """공개 인터페이스: load(article_ids=None) -> vector_store."""

    def load(self, article_ids=None):
        sql = """
            SELECT c.chunk_id, a.url, c.chunk_index, c.chunk_text,
                   c.token_count, e.embedding_token_count, a.title, a.press, a.published_at, e.embedding
            FROM rag.embeddings e
            JOIN rag.chunks c ON c.chunk_id = e.chunk_id
            JOIN rag.articles a ON a.article_id = c.article_id
            WHERE c.config_id = %s AND e.model_id = %s
        """
        params = [SERVICE_CONFIG_ID, SERVICE_MODEL_ID]
        # 변경: 필요한 기사만 조회할 수 있습니다. 자동 전체 적재는 하지 않습니다.
        if article_ids is not None:
            sql += " AND a.url = ANY(%s)"
            params.append(list(article_ids))
        sql += " ORDER BY a.url, c.chunk_index"

        with DATABASE.connect() as conn, conn.cursor() as cur:
            cur.execute("SELECT model_name, dimension FROM rag.embedding_models WHERE model_id = %s", (SERVICE_MODEL_ID,))
            model_name, dimension = cur.fetchone()
            cur.execute(sql, params)
            rows = cur.fetchall()

        # DB 결과의 순서에 맞춰 인덱스와 청크를 구성합니다.
        index = faiss.IndexFlatIP(dimension)
        chunks, vectors = [], []
        for chunk_id, url, number, text, tokens, embedding_tokens, title, press, published_at, vector in rows:
            metadata = {"title": title, "url": url, "press": press,
                        "published_at": published_at.astimezone(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S") if published_at is not None else None}
            # 청크 ID는 DB UUID, 기사 필터용 article_id는 원본 호출 계약에 맞춰 URL을 사용합니다.
            chunks.append({"chunk_id": str(chunk_id), "article_id": url, "chunk_index": number,
                           "text": text, "token_count": tokens, "embedding_token_count": embedding_tokens,
                           "metadata": metadata})
            vectors.append(vector)
        if vectors:
            index.add(np.ascontiguousarray(vectors, dtype="float32"))

        return {"index": index, "chunks": chunks, "embedding_model": model_name,
                "chunk_ids": [c["chunk_id"] for c in chunks]}
```

### CELL 15 — 셀 상단 설명 주석 교체

`# - class VectorSearchManager` 바로 아래의 두 설명 주석만 다음으로 교체합니다.

```python
#   ➔ 질문 임베딩·L2 정규화·FAISS 메모리 검색 및 pgvector DB 검색을 내부에서 처리합니다.
#   ➔ search()는 FAISS, search_db()는 pgvector 검색입니다. 두 결과를 통합하지 않습니다.
```

`#   → 질문 임베딩 + L2 정규화 → FAISS 검색 → 점수·기사 ID로 걸러 top_k개 반환` 주석을 다음으로 교체합니다.

```python
#   → 질문 임베딩 + L2 정규화 → 대상 기사만 FAISS 검색 → top_k개 반환
#   search_db(): SQL의 기사·설정 조건 → pgvector 내적 → top_k개 반환
```

### CELL 15 — VectorSearchManager.search() 함수 전체 교체 (생성자는 그대로)

```python
    def search(
        self,
        query,                # 검색할 질문 문자열
        vector_store,         # {"index": FAISS 인덱스, "chunks": 청크 목록} 형태의 저장소
        article_ids=None,     # 검색을 허용할 기사 ID (None=전체, 빈 목록=검색 안 함)
        top_k=4,              # 최대 반환 개수
        min_score=0.2,        # 이 점수 미만의 결과는 버림
    ):
        # 질문이 문자열이 아니거나 공백뿐이면 검색할 수 없으므로 오류
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query는 비어 있지 않은 문자열이어야 합니다.")

        # 임베딩 전 질문의 앞뒤 공백 제거
        query = query.strip()

        # top_k는 1 이상의 정수여야 한다. bool은 int의 하위 타입(True==1)이라 따로 걸러낸다.
        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
            raise ValueError("top_k는 1 이상의 정수여야 합니다.")

        # None은 전체 검색, 빈 목록은 검색할 기사가 없다는 의미입니다.
        # set으로 바꿔 두면 아래 반복문에서 포함 여부 확인(in)이 빠릅니다.
        allowed = None if article_ids is None else set(article_ids)
        # 저장소가 없거나(None) 허용 기사 목록이 비어 있으면 검색할 필요 없이 빈 결과
        if vector_store is None or allowed == set():
            return []

        # 호출자가 전달한 현재 메모리 저장소를 검색합니다. DB는 조회하지 않습니다.
        index = vector_store["index"]      # FAISS 인덱스(벡터 검색용)
        chunks = vector_store["chunks"]    # 인덱스 위치와 같은 순서의 원문 청크 목록

        # 인덱스가 없거나 벡터가 하나도 없으면 빈 결과
        if index is None or index.ntotal == 0:
            return []

        # 인덱스의 벡터 i번째 = 청크 목록의 i번째여야 한다. 개수가 다르면 저장소가 깨진 것이므로 오류
        if index.ntotal != len(chunks):
            raise ValueError("인덱스의 벡터 수와 청크 수가 일치하지 않습니다.")

        # 질문을 문서와 동일한 모델로 임베딩하고 float32로 변환합니다.
        # (FAISS는 float32 배열을 요구하며, 질문 1개이므로 형태는 (1, 차원))
        query_embedding = self.__model.encode(
            [query],
            convert_to_numpy=True,
            show_progress_bar=False,
        ).astype("float32")

        # 저장된 문서 벡터와 동일하게 L2 정규화를 적용합니다.
        # IndexFlatIP는 정규화된 벡터 간 내적을 계산하여 코사인 유사도를 구합니다.
        # (faiss.normalize_L2는 배열을 제자리(in-place)에서 정규화합니다)
        faiss.normalize_L2(query_embedding)

        # 변경: 기사 목록을 지정한 경우 검색 전에 대상 벡터 위치를 선별합니다.
        # 현재 수집분 전체를 검색하면 article_ids=None으로 호출하면 됩니다.
        if allowed is None:
            scores, indices = index.search(query_embedding, min(top_k, index.ntotal))
        else:
            selected = np.asarray([i for i, c in enumerate(chunks) if c.get("article_id") in allowed], dtype="int64")
            if not len(selected):
                return []
            # IndexFlatIP의 IDSelectorArray로 지정된 벡터만 내적 계산합니다.
            selector = faiss.IDSelectorArray(selected)
            params = faiss.SearchParameters(sel=selector)
            scores, indices = index.search(query_embedding, min(top_k, len(selected)), params=params)

        results = []
        # scores[0], indices[0]: 질문이 1개이므로 첫 행만 사용
        for score, chunk_idx in zip(scores[0], indices[0]):
            # FAISS는 후보를 채우지 못한 자리를 -1로 표시하므로 건너뜁니다.
            if chunk_idx < 0:
                continue

            # 내적 점수는 내림차순이므로 최소 점수 미만이면 중단합니다.
            # (이후 후보는 모두 더 낮은 점수라서 계속 볼 필요가 없음)
            if float(score) < min_score:
                break

            # 인덱스 위치와 같은 순서로 저장된 원문 청크를 가져옵니다.
            chunk = chunks[int(chunk_idx)]

            # 기존 UI와 RAG가 사용하는 반환 형식을 유지합니다.
            # 새 딕셔너리를 만들어 저장소의 원본 청크는 수정하지 않습니다.
            metadata = chunk.get("metadata") or {}   # 제목·언론사·날짜·URL 등 (없으면 빈 dict)
            results.append({
                **metadata,                          # 메타데이터를 먼저 펼치고
                **chunk,                             # 청크 필드를 덮어씀 (같은 키가 있으면 청크 값이 우선)
                "score": float(score),               # 이 질문과의 유사도 점수
                "retrieval_group": "related",        # 검색 그룹 표시 (관련 기사)
                "source_type": "related",            # 출처 유형 표시
            })

            # 필요한 개수를 채웠으면 종료
            if len(results) >= top_k:
                break

        return results
```

### CELL 15 — VectorSearchManager 클래스 끝에 search_db() 함수 추가 (클래스 내부 들여쓰기 유지)

```python
    def search_db(self, query, article_ids=None, top_k=4, min_score=0.2):
        """변경: DB 저장 데이터를 pgvector로 직접 검색합니다. FAISS와 독립된 검색입니다."""
        # 기존 search()의 입력 조건과 질문 임베딩 방식을 유지합니다.
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query는 비어 있지 않은 문자열이어야 합니다.")
        if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k < 1:
            raise ValueError("top_k는 1 이상의 정수여야 합니다.")
        allowed = None if article_ids is None else list(set(article_ids))
        if allowed == []:
            return []

        query_embedding = self.__model.encode([query.strip()], convert_to_numpy=True, show_progress_bar=False).astype("float32")
        faiss.normalize_L2(query_embedding)
        # pgvector의 <#>는 음의 내적입니다. 부호를 반전해 기존과 같은 점수를 사용합니다.
        # 변경: 해당 청킹·임베딩 설정과 대상 기사만 검색합니다.
        sql = """
            SELECT c.chunk_id, a.url, c.chunk_index, c.chunk_text, c.token_count,
                   e.embedding_token_count, a.title, a.press, a.published_at,
                   -(e.embedding <#> %s) AS score
            FROM rag.embeddings e
            JOIN rag.chunks c ON c.chunk_id = e.chunk_id
            JOIN rag.articles a ON a.article_id = c.article_id
            WHERE c.config_id = %s AND e.model_id = %s
        """
        params = [query_embedding[0], SERVICE_CONFIG_ID, SERVICE_MODEL_ID]
        if allowed is not None:
            sql += " AND a.url = ANY(%s)"
            params.append(allowed)
        # 정확 검색 기준: SQL에서 대상 청크를 내적 점수순으로 정렬하고 최대 K개만 반환합니다.
        sql += " ORDER BY score DESC, c.chunk_id LIMIT %s"
        params.append(top_k)
        with DATABASE.connect() as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()

        results = []
        for chunk_id, url, number, text, tokens, embedding_tokens, title, press, published_at, score in rows:
            if score < min_score:
                break
            # 변경: DB에서 조회한 시점을 KST 문자열로 변환. 기존 RAG 형식은 유지합니다.
            metadata = {"title": title, "url": url, "press": press,
                        "published_at": published_at.astimezone(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S") if published_at is not None else None}
            results.append({**metadata, "chunk_id": str(chunk_id), "article_id": url,
                            "chunk_index": number, "text": text, "token_count": tokens,
                            "embedding_token_count": embedding_tokens, "metadata": metadata,
                            "score": float(score), "retrieval_group": "related", "source_type": "related"})
        return results
```

### CELL 21 — 기존 설명 주석 각각 교체

기존 `#            → 14(VectorLoadManager) → 이 셀 → UI 셀`을 교체합니다.

```python
#            → 이 셀 → UI 셀 (CELL 14는 수동 불러오기용, 자동 호출하지 않음)
```

기존 `#   1) 벡터 저장소: VectorRepository (저장·복원·기사 ID 조회)`를 교체합니다.

```python
#   1) 벡터 저장소: VectorRepository (DB 저장·기사 URL 조회·현재 수집분 관리)
```

기존 `# ───────────── 1) 벡터 저장소 (CELL 13·14 래퍼) ─────────────`를 교체합니다.

```python
# ───────────── 1) 벡터 저장소 (CELL 13 래퍼) ─────────────
```

### CELL 21 — `class VectorRepository:`부터 다음 `# ───────────── 2) 전체 파이프라인` 영역 직전까지 클래스 전체 교체

```python
class VectorRepository:
    """DB 저장·기사 URL 조회를 연결하고 현재 수집분 vector_store만 메모리에 보관합니다.

    - 변경: 초기화 시 기존 벡터를 복원하지 않습니다.
    - add()는 이번에 생성한 청크·임베딩·정제 기사를 저장합니다.
    - 기존 누적 인덱스와 병합하지 않고 현재 수집분으로 store를 교체합니다.
    """

    def __init__(self):
        self._manager = VectorStoreManager()  # 변경: Drive 경로 인자 제거
        self.store = None                     # 변경: 기존 DB 벡터를 불러오지 않음

    def known_article_ids(self):
        """현재 설정으로 저장 완료된 기사 URL 집합. 기존 수집부의 URL 비교 방식 유지."""
        # 변경: 메모리 청크 대신 DB에서 URL만 조회합니다. 벡터는 읽지 않습니다.
        with DATABASE.connect() as conn, conn.cursor() as cur:
            cur.execute("""
                SELECT a.url
                FROM rag.articles a
                JOIN rag.chunks c ON c.article_id = a.article_id
                LEFT JOIN rag.embeddings e ON e.chunk_id = c.chunk_id AND e.model_id = %s
                WHERE c.config_id = %s
                GROUP BY a.url
                HAVING COUNT(*) = COUNT(e.embedding_id)
            """, (SERVICE_MODEL_ID, SERVICE_CONFIG_ID))
            return {row[0] for row in cur.fetchall()}

    def add(self, new_store, embeddings, articles):
        # 변경: 정제 기사 객체를 전달하여 pgvector 형식으로 저장합니다.
        self._manager.save(new_store, embeddings, articles)
        # 현재 수집분만 보관합니다. DB 저장본 재조회·병합은 하지 않습니다.
        self.store = new_store
```

### CELL 21 — `EvidencePipeline.ingest()` 내부의 `res = IngestResult()` 바로 아래에 추가

```python
        self.repository.store = None  # 변경: 이전 수집분 제거. 신규 청크가 없어도 이전 벡터가 남지 않습니다.
```

### CELL 21 — `EvidencePipeline.ingest()` 내부의 `self.repository.add(new_store, embeddings)` 호출 교체

```python
        self.repository.add(new_store, embeddings, res.used)  # 변경: 정제 기사 객체도 전달하여 DB에 저장
```

### CELL 21 — 마지막 조립 예시의 주석 각각 교체

기존 `# repo     = VectorRepository(SAVE_DIR)`를 교체합니다.

```python
# repo     = VectorRepository()  # 변경: Drive 경로 불필요
```

기존 `# vector_store = repo.store        # 검색에는 항상 repo.store를 사용`을 교체합니다.

```python
# vector_store = repo.store        # 현재 수집분의 독립 FAISS 검색용 (DB 검색에는 사용하지 않음)
```

### CELL 23 — HTML의 `벡터 DB(FAISS) 추가` 문자열만 교체

```text
벡터 DB(pgvector) 추가
```

### CELL 23 — `_build_pipeline()` 내부 `repo = globals().get("repository") or VectorRepository(SAVE_DIR)`와 바로 위 설명 주석 교체

```python
    # 변경: 기존 객체 재사용은 유지하되 Drive 복원 없이 DB 저장 객체를 생성합니다.
    repo = globals().get("repository") or VectorRepository()
```

### CELL 23 — `_build_pipeline()`의 `return EvidencePipeline(...)` 내부 `repository=repo,` 주석 교체

```python
        repository=repo,                                   # 변경: Neon DB 저장 및 현재 수집분 FAISS 관리
```

### CELL 23 — `_answer_db_only()` 내부 `retrieved = vector_search_manager.search(`부터 해당 호출의 닫는 괄호까지 교체

```python
    # 변경: 저장된 대상 기사만 pgvector 검색. 메모리 벡터 불러오기·병합 없음.
    retrieved = vector_search_manager.search_db(
        query=text,
        article_ids=ids,
        top_k=ASK_CONFIG["related_top_k"],
        min_score=ASK_CONFIG["related_min_score"],
    )
```

### CELL 23 — `_answer_question()` 내부 `retrieved = vector_search_manager.search(`부터 해당 호출의 닫는 괄호까지 교체

```python
    # 변경: 저장된 대상 기사만 pgvector 검색. 메모리 벡터 불러오기·병합 없음.
    retrieved = vector_search_manager.search_db(
        query=text,
        article_ids=info.get("article_ids", []),
        top_k=ASK_CONFIG["related_top_k"],
        min_score=ASK_CONFIG["related_min_score"],
    )
```

### CELL 23 — `_collect_evidence()` 내부 `vector_store = pipeline.repository.store` 주석만 교체

```python
    vector_store = pipeline.repository.store                        # 변경: 현재 수집분 메모리 저장소 동기화
```

## 검증 및 제한

- 이번 정정에서 원본과 DB 연결 참고 셀을 대조하여 연결 코드의 위치 및 교체 기준 문자열을 확인했습니다. 원본에 없는 DB 연결 셀은 기존 위치에 삽입하므로, 원본 기준 변경 대상은 CELL 1·2·10·13·14·15·21·23 및 마크다운 문구, 독립 연결 셀입니다. 연결 클래스 코드는 기존 참고 셀과 동일합니다. `EvidencePipeline.run()`, `freeze_db_snapshot()`, `ChunkEmbedder`, 수집·정제·청킹·RAG 생성 코드의 수정은 추가하지 않았습니다. 이번 정정에서는 전체 실행 검증을 하지 않았습니다.
- 실제 Neon 접속 및 GPU 실행은 하지 못했습니다. 기존 DB 코드에 나타난 테이블/컬럼/UNIQUE 키 및 `timestamptz`, 설정 ID 4·3을 전제로 합니다. 실제 제약조건, 벡터 차원, 등록 설정과 원본 모델·청킹 설정의 일치 여부는 DB에서 확인해야 합니다. 발행일/언론사 누락 시 None을 전달하며, DB에서 NOT NULL이면 저장에 실패할 수 있습니다. 기사 제외 정책이나 스키마 변경은 추가하지 않았습니다. 잘못된 날짜 문자열도 저장 단계에서 오류가 발생할 수 있습니다.
- 정제 본문/청크 불일치 검사는 새 청킹/임베딩 설정 또는 미완료 저장분에서 서로 다른 본문을 같은 DB ID에 연결하는 것을 막기 위한 최소 무결성 처리입니다. 완전 저장된 기존 기사는 그대로 건너뜁니다. 이 검사는 이번 구현에서 추가한 동작입니다. 기존 기사 본문 갱신 정책은 추가하지 않았습니다.
- DB에 `warnings` 컬럼이 확인되지 않아 DB 검색·수동 복원 결과에서 원래 경고 목록을 복원하지 않습니다. 원본 메모리 청크에는 경고 목록이 남습니다.
- `search_db()`라는 독립 메서드를 추가하여 기존 `search()`의 None 처리 및 호출 계약을 보존했습니다. FAISS 사전 필터는 IndexFlat의 IDSelectorArray를 사용합니다. 정확 pgvector 검색을 위해 점수 표현식으로 정렬하므로 ANN 인덱스 활용을 전제로 하지 않습니다.
- 기존 저장 후 검색 순서, 중복 수집 및 임베딩 방지, 질문 캐시는 유지합니다. 캐시 적중 시 메모리는 마지막 실제 수집분을 유지하지만 RAG는 캐시의 기사 URL로 DB를 직접 검색하므로 영향을 받지 않습니다.
