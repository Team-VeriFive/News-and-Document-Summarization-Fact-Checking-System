# CELL 12. ChunkEmbedder — 청크를 임베딩·벡터 스토어로 변환
#
# *** 의존성 ***
# (CELL 11. ArticleChunker: get_model())
# DATABASE, DEV_DATABASE (CELL 2): check_config_ids(), add_configs()
# model 중복 생성 방지
#
# - class EmbeddingConfig
#   ➔ 임베딩에 사용하는 설정값을 모아 관리하는 클래스입니다.
#   ➔ batch_size, embedding_dtype, input_template: 실제 임베딩에 쓰는 설정값입니다.
#   ➔ MODEL_NAME, WEIGHT_DTYPE, MAX_TOKENS, DIMENSION: 모델에서 읽어 채우는 기록용 정적 값입니다.
#   ➔ read_model(model): 위 정적 값을 모델에서 읽어 채웁니다.
#
# - class ChunkEmbedder
#   ➔ 청크 목록으로부터 임베딩 배열과 DB 저장용 청크 정보를 만듭니다.
#   ➔ 외부에서는 embed()를 호출해 결과를 받습니다.
#
# - __init__(self, model, config=None)
#   ➔ 사용할 모델과 임베딩 설정을 보관합니다.
#   ➔ __model: 청크를 임베딩하는 모델입니다.
#   ➔ __config: 임베딩 설정이며, 생략하면 EmbeddingConfig 기본값을 사용합니다.
#
# - init_configs_from_model(model, chunk_config, embedding_config)
#   ➔ 모델 생성 직후 한 번 호출합니다.
#   ➔ 두 설정 클래스의 기록용 정적 값을 모델에서 채우고, input_template 일치를 확인합니다.
#
# - check_config_ids()
#   ➔ init_configs_from_model() 다음에 호출합니다. 조회만 합니다.
#   ➔ 현재 설정과 같은 행이 DB에 있으면 CHUNK_CONFIG_ID / EMBEDDING_MODEL_ID에 넣습니다.
#   ➔ 없으면 오류를 냅니다. 개발자가 개발자 계정으로 add_configs()를 실행해 등록합니다.
#
# - add_configs()
#   ➔ 개발자가 직접 실행합니다. 개발자 계정(DEV_DATABASE)으로 접속합니다.
#   ➔ 등록되지 않은 설정만 INSERT ... RETURNING으로 추가하고
#     받은 ID를 CHUNK_CONFIG_ID / EMBEDDING_MODEL_ID에 넣습니다.
#
# - embed(self, chunks)
#   ➔ 청크 본문에 기사 제목 접두어를 붙여 임베딩 입력을 만듭니다.
#   ➔ 모델 출력을 float32로 변환하고 L2 정규화를 적용합니다.
#   ➔ FAISS 인덱스는 생성하지 않습니다.
#   ➔ 임베딩 배열과 vector_store를 함께 반환합니다.
#   ➔ 임베딩 행과 청크 목록의 순서를 동일하게 유지합니다.
#   ➔ vector_store에는 dimension, chunks, embedding_model, chunk_ids가 들어갑니다.
#
# embed() 흐름 요약
#   청크 → "기사제목 + 본문" 텍스트로 변환 → 임베딩 → float32 → L2 정규화
#   → (임베딩 배열, vector_store) 반환
#

from __future__ import annotations   # 타입 힌트를 문자열로 지연 평가
import json
from dataclasses import dataclass, asdict
from typing import ClassVar

import numpy as np

from ..database import DATABASE, DEV_DATABASE
from .chunker import ChunkConfig, CHUNK_CONFIG

# 변경: 하드코딩 대신 check_config_ids()로 채웁니다. (CELL 12)
# 다른 파일에서는 이 값을 import하지 말고 모듈 이름을 붙여 읽습니다. (예: embedder.CHUNK_CONFIG_ID)
# import한 값은 check_config_ids()가 나중에 바꾼 값을 따라가지 않기 때문입니다.
CHUNK_CONFIG_ID = None
EMBEDDING_MODEL_ID = None

@dataclass
class EmbeddingConfig:
    # 모델에서 읽어 채우는 기록용 정적 값 (read_model)
    MODEL_NAME: ClassVar[str | None] = None     # 모델 이름 (DB model_name 컬럼)
    WEIGHT_DTYPE: ClassVar[str | None] = None   # 모델 가중치 dtype
    MAX_TOKENS: ClassVar[int | None] = None     # 모델 최대 입력 토큰 수 (max_seq_length)
    DIMENSION: ClassVar[int | None] = None      # 임베딩 차원 (DB dimension 컬럼)
    batch_size: int = 16                        # 한 번에 모델에 넣을 청크 수
    embedding_dtype: str = "float32"            # 임베딩 결과 dtype
    input_template: str = "기사제목: {title}\n본문내용: {text}"   # 임베딩 입력 형식 (ChunkConfig와 같아야 함)

    @classmethod
    def read_model(cls, model):
        # 기록용 정적 값을 실제 모델에서 읽어 채웁니다.
        cls.MODEL_NAME = model[0].auto_model.config._name_or_path
        cls.WEIGHT_DTYPE = str(next(model.parameters()).dtype).replace("torch.", "")
        cls.MAX_TOKENS = model.max_seq_length
        cls.DIMENSION = model.get_sentence_embedding_dimension()


class ChunkEmbedder:
    """공개 인터페이스: embed(chunks) -> (embeddings, vector_store)."""

    def __init__(self, model, config=None):
        # 모델과 설정을 객체 내부에 보관하고 다른 파트의 전역 변수를 읽지 않습니다.
        # (이름 앞의 __ 때문에 클래스 밖에서는 직접 접근하기 어려운 '비공개' 속성)
        self.__model = model                # 임베딩 모델 (SentenceTransformer 형태)
        # 변경: 임베딩 설정을 받습니다. 설정이 없으면 기본값
        self.__config = config if config is not None else EmbeddingConfig()

    def embed(self, chunks):
        # 추상화: 호출자는 정규화 과정을 직접 실행하지 않습니다.
        # 제목 접두어 형식은 청킹에서 토큰 수를 계산한 형식과 같습니다.
        # (임베딩할 때와 토큰 수를 셀 때 같은 형식을 써야 청크 길이가 모델 입력 한도를 넘지 않음)
        # 제목이 없으면 빈 문자열이 들어가며, 제목을 본문 앞에 붙여 청크가 어느 기사 내용인지 모델이 알 수 있게 함
        # 변경: 설정의 input_template으로 임베딩 입력을 만듭니다.
        texts = [
            self.__config.input_template.format(title=c['metadata'].get('title') or '', text=c['text'])
            for c in chunks
        ]

        # 임베딩 벡터의 차원 수 (BGE-M3는 1024차원)
        dimension = self.__model.get_sentence_embedding_dimension()
        # 청크가 없을 때를 대비한 빈 배열 (0행 × dimension열)
        embeddings = np.empty((0, dimension), dtype=self.__config.embedding_dtype)   # 변경: 설정의 dtype

        if texts:
            # 모델 출력 → float32 변환 → L2 정규화
            embeddings = self.__model.encode(
                texts,
                batch_size=self.__config.batch_size,   # 변경: 설정의 배치 크기로 나눠 임베딩
                show_progress_bar=True,         # 진행 막대 표시
                convert_to_numpy=True,          # torch 텐서가 아니라 numpy 배열로 받기
            ).astype(self.__config.embedding_dtype)   # 변경: 설정의 dtype으로 변환

            norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
            np.divide(embeddings, norms, out=embeddings, where=norms != 0)

        # 출력 계약: embeddings의 i번째 행과 chunks의 i번째 항목이 대응합니다.
        vector_store = {
            "dimension": dimension,                          # 임베딩 차원
            "chunks": list(chunks),                          # 임베딩 행과 같은 순서
            "embedding_model": EmbeddingConfig.MODEL_NAME,   # 변경: 모델에서 읽은 모델 이름
            "chunk_ids": [c["chunk_id"] for c in chunks],    # 청크 ID 순서 (무결성 검사용)
        }
        return embeddings, vector_store


# 변경: 임베딩 설정 (개발자가 여기서 값을 바꿉니다)
EMBEDDING_CONFIG = EmbeddingConfig()


def init_configs_from_model(model, chunk_config, embedding_config):
    """모델에서 설정 기록값을 채우고, 두 설정이 서로 맞는지 확인합니다. 모델 생성 직후 한 번 호출합니다."""
    ChunkConfig.read_model(model)
    EmbeddingConfig.read_model(model)
    if chunk_config.input_template != embedding_config.input_template:
        raise ValueError("청킹·임베딩 input_template이 일치하지 않습니다.")


def check_config_ids():
    """현재 설정이 DB에 등록되어 있는지 조회만 하고, 있으면 설정 ID를 전역에 넣습니다."""
    global CHUNK_CONFIG_ID, EMBEDDING_MODEL_ID
    if ChunkConfig.TOKENIZER_NAME is None or EmbeddingConfig.MODEL_NAME is None:
        raise ValueError("init_configs_from_model()을 먼저 호출해야 합니다.")
    chunk_params = asdict(CHUNK_CONFIG)
    algorithm = chunk_params.pop("algorithm")
    chunk_params.update(tokenizer_name=ChunkConfig.TOKENIZER_NAME,
                        semantic_model=ChunkConfig.SEMANTIC_MODEL,
                        semantic_model_dtype=ChunkConfig.SEMANTIC_MODEL_DTYPE)
    embed_params = asdict(EMBEDDING_CONFIG)
    embed_params.update(max_tokens=EmbeddingConfig.MAX_TOKENS,
                        weight_dtype=EmbeddingConfig.WEIGHT_DTYPE)
    with DATABASE.connect() as conn, conn.cursor() as cur:
        cur.execute("""
            SELECT config_id FROM config.chunking_configs
            WHERE algorithm = %s AND parameters = %s::jsonb
        """, (algorithm, json.dumps(chunk_params)))
        config_row = cur.fetchone()
        cur.execute("""
            SELECT model_id FROM config.embedding_models
            WHERE model_name = %s AND dimension = %s AND parameters = %s::jsonb
        """, (EmbeddingConfig.MODEL_NAME, EmbeddingConfig.DIMENSION, json.dumps(embed_params)))
        model_row = cur.fetchone()
    missing = []
    if config_row is None:
        missing.append("청킹 설정(config.chunking_configs)")
    if model_row is None:
        missing.append("임베딩 설정(config.embedding_models)")
    if missing:
        raise ValueError(f"등록되지 않은 설정입니다: {', '.join(missing)}. "
                         "개발자 계정으로 add_configs()를 실행해 등록하세요.")
    CHUNK_CONFIG_ID, EMBEDDING_MODEL_ID = config_row[0], model_row[0]


def add_configs():
    """개발자 전용: 등록되지 않은 현재 설정만 DB에 추가하고, 설정 ID를 전역에 넣습니다."""
    global CHUNK_CONFIG_ID, EMBEDDING_MODEL_ID
    if ChunkConfig.TOKENIZER_NAME is None or EmbeddingConfig.MODEL_NAME is None:
        raise ValueError("init_configs_from_model()을 먼저 호출해야 합니다.")
    chunk_params = asdict(CHUNK_CONFIG)
    algorithm = chunk_params.pop("algorithm")
    chunk_params.update(tokenizer_name=ChunkConfig.TOKENIZER_NAME,
                        semantic_model=ChunkConfig.SEMANTIC_MODEL,
                        semantic_model_dtype=ChunkConfig.SEMANTIC_MODEL_DTYPE)
    embed_params = asdict(EMBEDDING_CONFIG)
    embed_params.update(max_tokens=EmbeddingConfig.MAX_TOKENS,
                        weight_dtype=EmbeddingConfig.WEIGHT_DTYPE)
    with DEV_DATABASE.connect() as conn, conn.cursor() as cur:   # 변경: 개발자 계정으로 접속
        cur.execute("""
            SELECT config_id FROM config.chunking_configs
            WHERE algorithm = %s AND parameters = %s::jsonb
        """, (algorithm, json.dumps(chunk_params)))
        row = cur.fetchone()
        if row is None:
            cur.execute("""
                INSERT INTO config.chunking_configs (algorithm, parameters)
                VALUES (%s, %s::jsonb) RETURNING config_id
            """, (algorithm, json.dumps(chunk_params)))
            row = cur.fetchone()
        config_id = row[0]
        cur.execute("""
            SELECT model_id FROM config.embedding_models
            WHERE model_name = %s AND dimension = %s AND parameters = %s::jsonb
        """, (EmbeddingConfig.MODEL_NAME, EmbeddingConfig.DIMENSION, json.dumps(embed_params)))
        row = cur.fetchone()
        if row is None:
            cur.execute("""
                INSERT INTO config.embedding_models (model_name, dimension, parameters)
                VALUES (%s, %s, %s::jsonb) RETURNING model_id
            """, (EmbeddingConfig.MODEL_NAME, EmbeddingConfig.DIMENSION, json.dumps(embed_params)))
            row = cur.fetchone()
        model_id = row[0]
    # 저장(트랜잭션)이 성공한 뒤에만 설정 ID를 전역에 남깁니다.
    CHUNK_CONFIG_ID, EMBEDDING_MODEL_ID = config_id, model_id
    print(f"설정 등록 완료: CHUNK_CONFIG_ID={config_id}, EMBEDDING_MODEL_ID={model_id}")
