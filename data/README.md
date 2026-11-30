# VeriFive 데이터

이 디렉터리는 프로젝트의 데이터 처리 결과와 재현에 활용할 고정 벡터 저장소를 보관합니다. 실제 운영 데이터는 Google Drive에서 관리하며 GitHub에 실시간으로 동기화하지 않습니다.

## 디렉터리 구조

```text
data/
├── README.md
└── chunking_vectorDB/
    ├── article_vector.index
    ├── article_chunks.json
    ├── vector_config.json
    └── db_snapshot_ids.json   # DB-only 평가용 추가 파일
```

| 파일 | 설명 |
| --- | --- |
| `article_vector.index` | FAISS IndexFlatIP 인덱스. L2 정규화된 1024차원 float32 임베딩을 저장합니다. |
| `article_chunks.json` | 인덱스 위치와 동일한 순서의 청크 본문 및 기사 메타데이터입니다. |
| `vector_config.json` | 임베딩 모델, 벡터 차원, 벡터 개수 및 청크 ID 순서 등 저장본의 검증 설정입니다. |
| `db_snapshot_ids.json` | DB-only RAG 평가 시 검색을 허용할 기사 ID 집합을 보존·재사용하기 위한 별도 파일입니다. |

IndexFlatIP는 벡터를 인덱스 자체에 저장하므로 별도의 임베딩 배열은 필요하지 않습니다. 앞의 세 파일은 벡터 저장소를 복원하는 데 사용되며, `db_snapshot_ids.json`은 DB-only 평가 범위를 관리하는 데 사용됩니다. 이 파일은 별도 추가 대상으로, 사용 시 실제 파일과 이를 읽는 최신 코드가 일치해야 합니다.

## 저장 데이터 정보

| 항목 | 값 |
| --- | --- |
| 임베딩 모델 | BAAI/bge-m3 |
| 벡터 차원 | 1024 |
| 등록된 벡터 수 | 1,739 (`vector_config.json` 기준) |
| 인덱스 | IndexFlatIP |
| 데이터 타입 | float32 |
| 정규화 | L2 정규화 |
| 청킹 설정 | 최신 코드 기준 500토큰 / 최대 오버랩 50토큰 |

벡터 수는 저장소의 설정 파일에 기록된 수치이며, 전체 인덱스와 청크의 일치 여부 및 DB-only 스냅샷 기사 수는 실제 복원 시 확인합니다.

## 저장본 복원

1. [chunking_vectorDB/](chunking_vectorDB/)의 벡터 저장 파일 세 개를 동일한 Google Drive 폴더에 복사합니다. 운영 저장본을 덮어쓰지 않도록 별도 경로를 사용합니다.
2. DB-only 비교 범위를 유지할 경우 `db_snapshot_ids.json`도 복사합니다. 해당 파일을 읽는 코드와 저장 경로를 확인합니다.
3. [최신 평가용 노트북](../notebooks/code%28for_eval%29.ipynb)의 `SAVE_DIR`을 해당 폴더로 지정합니다.
4. `VectorLoadManager`, `VectorRepository` 및 파이프라인 초기화 셀을 실행하여 저장본을 복원합니다.
5. 인덱스 벡터 개수와 청크 개수, 모델 및 차원, 인덱스와 청크 ID 순서의 일치 여부를 확인합니다. 스냅샷 기사 ID는 실제 저장된 기사에 대응하는지 확인합니다.

## 공개 기준

- 기사 본문·청크·검색 결과의 재배포 권한을 확인한 후 등록합니다.
- 본문을 변경하는 경우 해당 데이터에 맞춰 다시 청킹·임베딩·색인합니다.
- 인증 정보, 개인정보, 운영 백업 및 불필요한 실행 로그는 공개하지 않습니다.
- 저장본을 교체할 때는 동일 시점의 세 파일과 DB-only 평가용 스냅샷의 대응 관계를 확인합니다.
