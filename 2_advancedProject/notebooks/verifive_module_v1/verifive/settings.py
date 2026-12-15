"""설정 값 묶음.

노트북의 설정 상수·dict·설정 클래스를 불변 dataclass로 모았다. 기본값은 노트북과 같다.
값을 바꿀 때는 객체를 새로 만들어 조립 파일(app.py)에서 넘긴다. 예: ChunkConfig(max_tokens=400)

※ ChunkConfig·EmbeddingConfig의 필드는 DB config 테이블의 parameters JSON에 그대로 들어간다.
  필드 이름이나 값을 바꾸면 기존 설정 행을 찾지 못하므로, 바꾼 뒤에는 개발자 계정으로 설정을 등록해야 한다.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class DatabaseSettings:
    """Neon(PostgreSQL) 접속 정보. 비밀번호는 repr에 나오지 않는다."""
    host: str
    dbname: str
    user: str
    password: str = field(repr=False)

    @classmethod
    def from_env(cls, user_key="DB_SERVICE_USER", password_key="DB_SERVICE_PASSWORD"):
        """환경 변수(.env)에서 읽는다. 기본은 서비스 계정, 개발자 계정은 ("DB_USER", "DB_PASSWORD")."""
        keys = {"host": "DB_HOST", "dbname": "DB_NAME", "user": user_key, "password": password_key}
        values = {name: os.getenv(key) for name, key in keys.items()}
        missing = [keys[name] for name, value in values.items() if not value]
        if missing:
            raise ValueError(f".env에 DB 접속 정보가 없습니다: {', '.join(missing)}")
        return cls(**values)


@dataclass(frozen=True)
class RelatedNewsConfig:
    """관련 기사 검색·수집 설정 (질문 한 건 기준). 노트북 CELL 3의 RELATED_NEWS_CONFIG."""
    max_keywords: int = 6               # 검색에 쓸 키워드의 최대 개수
    max_queries: int = 3                # 질문 한 건당 만들 검색어의 최대 개수
    results_per_query: int = 7          # 검색어 한 개당 받아 올 API 검색 결과 수(1~100)
    max_articles_per_question: int = 3  # 질문 한 건당 채택할 관련 기사 수 (재사용 기사 포함)
    max_fetch_per_question: int = 6     # 질문 한 건당 새로 본문을 수집해 볼 기사 수의 상한
    timeout: float = 10                 # 검색 API 요청 제한 시간(초)
    attempts: int = 3                   # 검색 API 호출 최대 시도 횟수 (첫 시도 포함)
    request_interval: float = 0.1       # 검색 API 호출 직전에 두는 대기 시간(초)


@dataclass(frozen=True)
class ChunkConfig:
    """청킹 설정. 노트북 CELL 11. (DB config.chunking_configs의 algorithm 컬럼 + parameters)"""
    algorithm: str = "hybrid_semantic"  # 청킹 방식 (DB algorithm 컬럼)
    max_tokens: int = 500               # 제목 접두어를 포함한 청크 상한
    overlap_tokens: int = 50            # 청크 사이의 최대 겹침
    reserve_tokens: int = 2             # 시작·끝 특수 토큰 자리
    split_strategy: str = "paragraph"   # 기본 단위: paragraph 또는 sentence
    breakpoint_percentile: float = 95   # 의미 경계 거리의 백분위수
    buffer_size: int = 1                # 의미 분석에 포함할 앞뒤 문장 수
    batch_size: int = 8                 # 의미 분석 임베딩 배치 크기
    input_template: str = "기사제목: {title}\n본문내용: {text}"   # 임베딩 입력 형식 (EmbeddingConfig와 같아야 함)


@dataclass(frozen=True)
class EmbeddingConfig:
    """임베딩 설정. 노트북 CELL 12. (DB config.embedding_models의 parameters 일부)"""
    batch_size: int = 16                # 한 번에 모델에 넣을 청크 수
    embedding_dtype: str = "float32"    # 임베딩 결과 dtype
    input_template: str = "기사제목: {title}\n본문내용: {text}"   # 임베딩 입력 형식 (ChunkConfig와 같아야 함)


@dataclass(frozen=True)
class ModelProfile:
    """임베딩 모델에서 읽은 고유값. 하이퍼파라미터가 아니므로 사용자가 정하지 않는다.

    노트북에서는 ChunkConfig·EmbeddingConfig의 ClassVar(TOKENIZER_NAME, SEMANTIC_MODEL, MODEL_NAME,
    WEIGHT_DTYPE, MAX_TOKENS, DIMENSION)에 채웠다. 모델 로드 후 indexing.read_model_profile()로 만든다.
    """
    model_name: str      # 모델 이름 (DB embedding_models.model_name, 청킹 semantic_model)
    weight_dtype: str    # 가중치 dtype (임베딩 weight_dtype, 청킹 semantic_model_dtype)
    tokenizer_name: str  # 토크나이저 이름 (청킹 tokenizer_name)
    max_tokens: int      # 모델 최대 입력 토큰 수 (max_seq_length)
    dimension: int       # 임베딩 차원 (DB embedding_models.dimension)


@dataclass(frozen=True)
class GenerationConfig:
    """답변 생성(vLLM) 설정. 노트북 CELL 16·19."""
    model_name: str = "Qwen/Qwen2.5-14B-Instruct-AWQ"
    # 모델·토크나이저 revision 고정 (평가 중 모델 업데이트로 결과가 바뀌지 않게)
    revision: str = "539535859b135b0244c91f3e59816150c8056698"
    max_model_len: int = 8192           # 프롬프트 + 근거 + 답변의 최대 토큰 수
    max_new_tokens: int = 512           # 답변으로 새로 생성할 최대 토큰 수
    gpu_memory_utilization: float = 0.65   # vLLM이 쓸 GPU 메모리 비율 (나머지는 임베딩 모델용)
    # 인용([근거 N])을 허용할 기사 종류. ("related",)이면 근거 기사만 인용 가능
    citable_source_types: tuple = ("related",)


@dataclass(frozen=True)
class AskConfig:
    """질문 처리·응답 설정. 노트북 cell 23의 ASK_CONFIG, SNIPPET_CHARS, MAX_QUESTION_CHARS."""
    related_top_k: int = 4              # 검색해서 답변에 쓸 최대 청크 수
    related_min_score: float = 0.2      # 검색 결과에 포함할 최소 유사도 점수
    snippet_chars: int = 220            # 결과창에 보여 줄 참조 구절 길이
    max_question_chars: int = 2000      # 입력 질문 최대 길이
