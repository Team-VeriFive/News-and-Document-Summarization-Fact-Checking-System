"""ChunkEmbedder — 청크를 임베딩 배열과 저장용 vector_store로 변환. 노트북 CELL 12.

embed() 흐름: 청크 → input_template으로 "기사제목 + 본문" 텍스트 → 임베딩 → embedding_dtype 변환 → L2 정규화
"""
from __future__ import annotations

import numpy as np

from ..settings import EmbeddingConfig
from .model import model_name


class ChunkEmbedder:
    """공개 인터페이스: embed(chunks) -> (embeddings, vector_store).

    model: 청크를 임베딩하는 모델 (SentenceTransformer 형태)
    config: EmbeddingConfig. 생략하면 기본값
    """

    def __init__(self, model, config=None):
        self.__model = model
        self.__config = config if config is not None else EmbeddingConfig()

    def embed(self, chunks):
        # 임베딩 입력 형식은 청킹에서 토큰 수를 센 형식과 같다 (같아야 청크가 모델 입력 한도를 넘지 않음)
        texts = [
            self.__config.input_template.format(title=c['metadata'].get('title') or '', text=c['text'])
            for c in chunks
        ]

        dimension = self.__model.get_sentence_embedding_dimension()   # BGE-M3는 1024차원
        # 청크가 없을 때를 대비한 빈 배열 (0행 × dimension열)
        embeddings = np.empty((0, dimension), dtype=self.__config.embedding_dtype)

        if texts:
            embeddings = self.__model.encode(
                texts,
                batch_size=self.__config.batch_size,   # 배치 단위로 나눠 임베딩
                show_progress_bar=True,
                convert_to_numpy=True,
            ).astype(self.__config.embedding_dtype)
            # L2 정규화: 벡터 길이를 1로 맞춰 내적 = 코사인 유사도
            norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
            np.divide(embeddings, norms, out=embeddings, where=norms != 0)

        # 출력 계약: embeddings의 i번째 행과 chunks의 i번째 항목이 대응한다.
        vector_store = {
            "dimension": dimension,                          # 임베딩 차원
            "chunks": list(chunks),                          # 임베딩 행과 같은 순서
            "embedding_model": model_name(self.__model),     # 사용한 모델 이름
            "chunk_ids": [c["chunk_id"] for c in chunks],    # 청크 ID 순서 (무결성 검사용)
        }
        return embeddings, vector_store
