# VeriFive 데이터

Google Drive에서 관리하는 벡터 저장소의 데이터 처리 결과와 DB-only RAG의 검색 대상 정보를 보관하는 디렉터리입니다. GitHub의 데이터는 특정 시점의 저장본이며 운영 데이터와 실시간으로 동기화되지 않습니다.

## 디렉터리 구조

```text
data/
├── README.md
└── chunking_vectorDB/
    ├── article_vector.index
    ├── article_chunks.json
    ├── vector_config.json
    └── db_snapshot_ids.json
```

## 파일 설명

| 파일 | 설명 |
| --- | --- |
| `article_vector.index` | FAISS IndexFlatIP 인덱스. L2 정규화된 1024차원 float32 임베딩 벡터를 저장합니다. |
| `article_chunks.json` | 벡터 인덱스와 동일한 순서의 청크 본문 및 기사 메타데이터입니다. |
| `vector_config.json` | 임베딩 모델, 벡터 차원, 벡터 개수 및 청크 ID 순서 등 저장본의 검증 정보입니다. |
| `db_snapshot_ids.json` | DB-only RAG 비교에 사용할 검색 대상 기사 ID 집합입니다. |

## 데이터 설정

| 항목 | 값 |
| --- | --- |
| 임베딩 모델 | BAAI/bge-m3 |
| 벡터 차원 | 1024 |
| 인덱스 | FAISS IndexFlatIP |
| 벡터 데이터 타입 | float32 |
| 정규화 | L2 정규화 |
| 청킹 상한 | 500토큰 (제목 접두어 포함) |
| 최대 오버랩 | 50토큰 |

IndexFlatIP는 임베딩 벡터를 인덱스 내부에 직접 저장합니다. 검색 결과의 인덱스 위치는 `article_chunks.json`의 청크 위치와 대응합니다. `vector_config.json`은 모델 및 데이터 일관성 확인에 사용되며, `db_snapshot_ids.json`은 DB-only RAG의 기사 검색 범위를 관리하는 별도 파일입니다.
