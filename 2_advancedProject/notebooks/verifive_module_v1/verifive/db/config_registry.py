"""청킹·임베딩 설정 ID 확인과 등록. 노트북 CELL 12의 check_config_ids(), add_configs().

노트북은 결과 ID를 전역 CHUNK_CONFIG_ID / EMBEDDING_MODEL_ID에 넣었다.
여기서는 ConfigRegistry 객체가 보관하고, 저장소(PostgresArticleStore)가 ids()로 받아 쓴다.
"""
from __future__ import annotations

import json
from dataclasses import asdict

_SELECT_CHUNK = """
    SELECT config_id FROM config.chunking_configs
    WHERE algorithm = %s AND parameters = %s::jsonb
"""
_INSERT_CHUNK = """
    INSERT INTO config.chunking_configs (algorithm, parameters)
    VALUES (%s, %s::jsonb) RETURNING config_id
"""
_SELECT_MODEL = """
    SELECT model_id FROM config.embedding_models
    WHERE model_name = %s AND dimension = %s AND parameters = %s::jsonb
"""
_INSERT_MODEL = """
    INSERT INTO config.embedding_models (model_name, dimension, parameters)
    VALUES (%s, %s, %s::jsonb) RETURNING model_id
"""


class ConfigRegistry:
    """현재 청킹·임베딩 설정이 DB에 등록되어 있는지 확인하고, 그 ID를 보관한다.

    - check(): 서비스 계정으로 조회만 한다. 서버 시작 시 호출. 없으면 오류.
    - register(): 개발자가 직접 호출. 개발자 계정으로 없는 설정만 INSERT.
    - ids(): (config_id, model_id). check()나 register()가 성공하기 전에는 오류.
    """

    def __init__(self, database, chunk_config, embedding_config, profile, dev_database=None):
        # 청킹 토큰 수 계산과 임베딩 입력이 같은 형식이어야 청크가 모델 입력 한도를 넘지 않는다.
        if chunk_config.input_template != embedding_config.input_template:
            raise ValueError("청킹·임베딩 input_template이 일치하지 않습니다.")
        self.__database = database
        self.__dev_database = dev_database
        self.__chunk_config = chunk_config
        self.__embedding_config = embedding_config
        self.__profile = profile
        self.__ids = None

    def ids(self):
        if self.__ids is None:
            raise ValueError("설정 ID가 없습니다. ConfigRegistry.check()를 먼저 실행해야 합니다.")
        return self.__ids

    def check(self):
        algorithm, chunk_json = self.__chunk_parameters()
        embed_args = self.__embedding_arguments()
        with self.__database.connect() as conn, conn.cursor() as cur:
            cur.execute(_SELECT_CHUNK, (algorithm, chunk_json))
            config_row = cur.fetchone()
            cur.execute(_SELECT_MODEL, embed_args)
            model_row = cur.fetchone()
        missing = []
        if config_row is None:
            missing.append("청킹 설정(config.chunking_configs)")
        if model_row is None:
            missing.append("임베딩 설정(config.embedding_models)")
        if missing:
            raise ValueError(f"등록되지 않은 설정입니다: {', '.join(missing)}. "
                             "개발자 계정으로 ConfigRegistry.register()를 실행해 등록하세요.")
        self.__ids = (config_row[0], model_row[0])
        return self.__ids

    def register(self):
        if self.__dev_database is None:
            raise ValueError("설정 등록에는 개발자 계정 연결(dev_database)이 필요합니다.")
        algorithm, chunk_json = self.__chunk_parameters()
        embed_args = self.__embedding_arguments()
        with self.__dev_database.connect() as conn, conn.cursor() as cur:
            cur.execute(_SELECT_CHUNK, (algorithm, chunk_json))
            row = cur.fetchone()
            if row is None:
                cur.execute(_INSERT_CHUNK, (algorithm, chunk_json))
                row = cur.fetchone()
            config_id = row[0]
            cur.execute(_SELECT_MODEL, embed_args)
            row = cur.fetchone()
            if row is None:
                cur.execute(_INSERT_MODEL, embed_args)
                row = cur.fetchone()
            model_id = row[0]
        # 저장(트랜잭션)이 성공한 뒤에만 ID를 남긴다.
        self.__ids = (config_id, model_id)
        print(f"설정 등록 완료: config_id={config_id}, model_id={model_id}")
        return self.__ids

    def __chunk_parameters(self):
        """(algorithm, parameters JSON). 설정 필드 + 모델에서 읽은 기록값."""
        params = asdict(self.__chunk_config)
        algorithm = params.pop("algorithm")
        params.update(tokenizer_name=self.__profile.tokenizer_name,
                      semantic_model=self.__profile.model_name,
                      semantic_model_dtype=self.__profile.weight_dtype)
        return algorithm, json.dumps(params)

    def __embedding_arguments(self):
        """(model_name, dimension, parameters JSON)."""
        params = asdict(self.__embedding_config)
        params.update(max_tokens=self.__profile.max_tokens, weight_dtype=self.__profile.weight_dtype)
        return self.__profile.model_name, self.__profile.dimension, json.dumps(params)
