import json
from copy import deepcopy
from pathlib import Path
import faiss
import numpy as np

# CELL 12. VectorStoreManager — Google Drive 누적 저장
#
# *** 의존성 ***
# (CELL 14. VectorLoadManager)
#
# - class VectorStoreManager
#   ➔ 지정한 Google Drive 경로에 벡터 스토어를 누적 저장합니다.
#   ➔ 외부에서는 save()를 호출하고, 파일 읽기·쓰기 과정은 내부에서 처리합니다.
#
# - __init__(self, save_dir)
#   ➔ 저장 폴더와 인덱스·청크·설정 파일의 경로를 보관합니다.
#   ➔ __directory: 저장 폴더의 경로입니다.
#   ➔ __index_path: article_vector.index의 경로입니다.
#   ➔ __chunks_path: article_chunks.json의 경로입니다.
#   ➔ __config_path: vector_config.json의 경로입니다.
#
# - save(self, vector_store, embeddings)
#   ➔ 외부에서 이번 처리 결과를 저장할 때 사용하는 공개 메서드입니다.
#   ➔ 입력 청크를 복사하고 청크 수와 임베딩 배열의 크기를 확인합니다.
#   ➔ 기존 인덱스가 있으면 VectorLoadManager.load()로 저장본을 불러옵니다.
#   ➔ 기존 인덱스가 없으면 전달받은 인덱스를 복제하고 비웁니다.
#   ➔ 다른 기사의 데이터는 유지하며 청크와 인덱스의 순서를 맞춥니다.
#   ➔ 누적 인덱스, 청크 목록, 모델·차원·청크 순서 정보를 파일에 기록합니다.
#   ➔ 이전 기사까지 포함한 누적 vector_store를 반환합니다.
#
# save() 흐름 요약
#   입력 복사·크기 검증
#   ├─ 저장본 있음: 불러오기 → 새 기사만 골라내기 → (없으면 그대로 반환) → 모델·차원 검증
#   └─ 저장본 없음: 전달받은 인덱스 구조를 복제해 비우기
#   → (필요 시 학습) 벡터 추가 → 청크 목록 확장 → 설정 기록 → 파일 3개 저장 → 누적 store 반환
#
# ※ Path, deepcopy, np(numpy), faiss, json은 앞 셀에서 import 되어 있다고 가정합니다.

class VectorStoreManager:
    """공개 인터페이스: save(vector_store, embeddings) -> 누적 vector_store."""

    def __init__(self, save_dir):
        # 은닉화: 파일 이름과 경로 구성은 클래스 내부에서 관리합니다.
        # (이름 앞의 __ 때문에 클래스 밖에서는 직접 접근하기 어려운 '비공개' 속성)
        self.__directory = Path(save_dir)
        self.__index_path = self.__directory / "article_vector.index"   # FAISS 인덱스
        self.__chunks_path = self.__directory / "article_chunks.json"   # 청크 원문·메타데이터
        self.__config_path = self.__directory / "vector_config.json"    # 무결성 검사용 설정

    def save(self, vector_store, embeddings):
        # 입력을 복사해 호출자의 청크와 저장 결과를 분리합니다.
        # (deepcopy: 이후 청크를 가공해도 호출자의 원본 vector_store가 바뀌지 않음)
        new_chunks = deepcopy(vector_store["chunks"])
        # 임베딩을 float32의 연속된 메모리 배열로 변환 (FAISS가 요구하는 형식)
        new_vectors = np.ascontiguousarray(embeddings, dtype="float32")

        # 벡터 배열의 모양이 (청크 수, 인덱스 차원)과 같아야 한다. 다르면 청크와 벡터가 어긋난 것
        if new_vectors.shape != (len(new_chunks), vector_store["index"].d):
            raise ValueError("청크 수·벡터 수·차원이 일치해야 합니다.")

        if self.__index_path.is_file():
            # ── 이미 저장본이 있는 경우: 이어서 누적 ──
            # 같은 파트의 공개 메서드로 기존 저장본을 불러옵니다.
            saved = VectorLoadManager(self.__directory).load()
            index, chunks = saved["index"], saved["chunks"]

            # 이미 저장된 기사 ID에 속한 청크는 모두 건너뜁니다.
            known_article_ids = {c["article_id"] for c in chunks}
            # 새 청크 중 저장본에 없는 기사의 청크만 위치 번호(i)로 골라냄
            keep = [
                i for i, c in enumerate(new_chunks)
                if c["article_id"] not in known_article_ids
            ]

            # 신규 기사가 없으면 파일을 다시 쓰지 않습니다.
            if not keep:
                return saved

            # 임베딩 모델이나 차원이 다르면 벡터 공간이 달라 한 인덱스에 섞을 수 없으므로 오류
            if (
                saved["embedding_model"] != vector_store["embedding_model"]
                or index.d != new_vectors.shape[1]
            ):
                raise ValueError("저장본과 임베딩 모델·차원이 다릅니다.")

            # 같은 위치 번호로 청크와 벡터를 골라 대응 순서를 유지합니다.
            new_chunks = [new_chunks[i] for i in keep]
            new_vectors = new_vectors[keep]

        else:
            # ── 최초 저장: 저장본이 없는 경우 ──
            # 최초 저장에서는 전달받은 인덱스 구조를 복제하고 비웁니다.
            index = faiss.clone_index(vector_store["index"])   # 인덱스 설정(SQ8 등)을 그대로 복제
            index.reset()                                      # 복제본에서 벡터를 모두 제거해 빈 인덱스로
            chunks = []

        # 기존 데이터는 유지하고 신규 기사의 벡터·청크만 추가합니다.
        if new_chunks:
            # SQ8 같은 양자화 인덱스는 벡터를 추가하기 전에 값의 범위를 학습해야 한다.
            # (이미 학습된 저장본 인덱스는 건너뛰고, 최초 저장일 때만 학습)
            if not index.is_trained:
                index.train(new_vectors)
            index.add(new_vectors)                 # 인덱스 끝에 벡터 추가

        chunks.extend(new_chunks)                  # 청크 목록도 같은 순서로 끝에 추가 (인덱스 i번째 = 청크 i번째)

        # 불러올 때 무결성 검사에 쓸 설정값을 만듭니다.
        config = {
            "embedding_model": vector_store["embedding_model"],
            "dimension": index.d,
            "vector_count": index.ntotal,
            "chunk_ids": [c["chunk_id"] for c in chunks],   # 청크 ID 순서
        }

        # 추상화: 인덱스·청크·설정의 파일 저장을 내부에서 처리합니다.
        faiss.write_index(index, str(self.__index_path))   # FAISS 인덱스를 파일로 저장

        # 청크 목록과 설정을 JSON 파일로 저장 (한글이 깨지지 않게 ensure_ascii=False)
        for path, data in (
            (self.__chunks_path, chunks),
            (self.__config_path, config),
        ):
            with path.open("w", encoding="utf-8") as file:
                json.dump(data, file, ensure_ascii=False, indent=2)

        # 이전 기사까지 포함한 누적 vector_store를 반환 (VectorLoadManager.load()와 같은 형식)
        return {
            "index": index,
            "chunks": chunks,
            "embedding_model": config["embedding_model"],
            "chunk_ids": config["chunk_ids"],
        }

# CELL 13. VectorLoadManager (임시) — Google Drive 저장본 불러오기
#
# - class VectorLoadManager
#   ➔ 지정한 Google Drive 경로에서 저장된 벡터 스토어를 불러옵니다.
#   ➔ 외부에서는 load()를 호출하고, 파일 형식별 복원은 내부에서 처리합니다.
#
# - __init__(self, save_dir)
#   ➔ 불러올 폴더와 인덱스·청크·설정 파일의 경로를 보관합니다.
#   ➔ __directory: 저장본이 위치한 폴더의 경로입니다.
#   ➔ __index_path: 읽을 FAISS 인덱스 파일의 경로입니다.
#   ➔ __chunks_path: 읽을 청크 JSON 파일의 경로입니다.
#   ➔ __config_path: 읽을 설정 JSON 파일의 경로입니다.
#
# - load(self)
#   ➔ FAISS 인덱스와 청크·설정 JSON을 읽습니다.
#   ➔ 벡터 수, 청크 수, 벡터 차원, 청크 ID 순서가 일치하는지 확인합니다.
#   ➔ 서로 맞지 않으면 오류를 발생시켜 불일치한 저장본의 사용을 막습니다.
#   ➔ index, chunks, embedding_model, chunk_ids를 가진 vector_store를 반환합니다.
#   ➔ 모델 로딩이나 임베딩 재계산 없이 저장된 결과를 복원합니다.
#
# 저장 폴더에 있어야 하는 파일 3개
#   article_vector.index  : FAISS 벡터 인덱스
#   article_chunks.json   : 청크 원문과 메타데이터 목록 (인덱스 순서와 동일)
#   vector_config.json    : 벡터 수, 차원, 청크 ID 순서, 임베딩 모델명 (무결성 검사용)
#
# ※ Path, faiss, json은 앞 셀에서 import 되어 있다고 가정합니다.


class VectorLoadManager:
    """공개 인터페이스: load() -> vector_store."""

    def __init__(self, save_dir):
        # 저장 폴더와 그 안의 파일 3개의 경로를 미리 만들어 둡니다.
        # (이름 앞의 __ 때문에 클래스 밖에서는 직접 접근하기 어려운 '비공개' 속성)
        self.__directory = Path(save_dir)
        self.__index_path = self.__directory / "article_vector.index"
        self.__chunks_path = self.__directory / "article_chunks.json"
        self.__config_path = self.__directory / "vector_config.json"

    def load(self):
        # 추상화: 호출자는 파일 형식이나 FAISS 복원 방법을 알 필요가 없습니다.
        # FAISS 인덱스 파일을 읽어 인덱스 객체로 복원 (faiss는 문자열 경로를 받으므로 str 변환)
        index = faiss.read_index(str(self.__index_path))

        # 청크 목록(JSON)을 읽습니다. 인덱스의 i번째 벡터 = 이 목록의 i번째 청크.
        with self.__chunks_path.open("r", encoding="utf-8") as file:
            chunks = json.load(file)

        # 저장 당시의 설정(벡터 수, 차원, 청크 ID 순서, 모델명)을 읽습니다.
        with self.__config_path.open("r", encoding="utf-8") as file:
            config = json.load(file)

        # 다른 파트에 서로 맞지 않는 인덱스·청크가 전달되는 것을 막습니다.
        chunk_ids = [c["chunk_id"] for c in chunks]    # 현재 청크 파일의 ID 순서
        if (
            index.ntotal != len(chunks)                # 인덱스의 벡터 수 ≠ 청크 수
            or index.ntotal != config["vector_count"]  # 인덱스의 벡터 수 ≠ 설정에 기록된 벡터 수
            or index.d != config["dimension"]          # 인덱스의 벡터 차원 ≠ 설정에 기록된 차원
            or chunk_ids != config["chunk_ids"]        # 청크 ID의 내용이나 순서가 저장 당시와 다름
        ):
            raise ValueError(
                "저장된 인덱스·청크·구성 정보가 일치하지 않습니다."
            )

        # 임베딩·저장 클래스와 동일한 공개 출력 형식으로 반환합니다.
        return {
            "index": index,                            # FAISS 인덱스 (검색에 사용)
            "chunks": chunks,                          # 청크 원문·메타데이터 목록
            "embedding_model": config["embedding_model"],  # 임베딩에 쓴 모델명
            "chunk_ids": chunk_ids,                    # 청크 ID 순서
        }
