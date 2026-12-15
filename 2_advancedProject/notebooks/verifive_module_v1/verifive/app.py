"""조립 파일 (composition root). 모든 구현 객체를 여기서만 만들고 생성자로 연결한다.

노트북 CELL 2(vLLM 환경 변수), DB 연결 셀, CELL 20(생성기 적재), cell 23의 _build_pipeline()과 서버 실행부를 대신한다.

사용 (run.ipynb):
    from verifive import app
    services = app.build_services()      # 모델 적재·설정 확인·객체 조립
    app.serve(services)                  # 서버·ngrok 실행, 메인 스레드에서 작업 처리 (블로킹)
"""
from __future__ import annotations

import os
import sys
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from .api import JobManager, create_app
from .collect import NaverNewsSource
from .db import ConfigRegistry, DatabaseConnectionManager, PostgresArticleStore, QuestionLog
from .indexing import ArticleChunker, ChunkEmbedder, create_model, read_model_profile
from .pipeline import AnswerService, EvidencePipeline
from .rag import ClaimJudge, RAGGenerator
from .search import VectorSearchManager
from .settings import (AskConfig, ChunkConfig, DatabaseSettings, EmbeddingConfig, GenerationConfig,
                       RelatedNewsConfig)

# 이 프로세스에서 실행 중인 웹 서버. 셀을 다시 실행했을 때 이전 서버를 끄기 위해 모듈 수준에 하나만 둔다.
# (노트북은 globals().get("server")로 같은 일을 했다. 한 프로세스에 서버는 하나이므로 전역이 맞다)
_current_server = None


@dataclass
class Services:
    """조립된 객체 묶음. run.ipynb가 보관하고, 서버 재시작 시 다시 만들지 않고 serve()에 넘긴다."""
    generator: Any
    model: Any
    registry: Any
    store: Any
    pipeline: Any
    searcher: Any
    answer_service: Any
    jobs: Any
    web_app: Any
    configs: dict = field(default_factory=dict)


def configure_runtime():
    """vLLM·GPU 환경 설정. 노트북 CELL 2와 CELL 20의 실행문."""
    # vLLM이 별도 프로세스를 띄우지 않고 현재 프로세스 안에서 실행되도록 함 (멀티프로세싱 끔)
    os.environ["VLLM_ENABLE_V1_MULTIPROCESSING"] = "0"
    # 다른 프레임워크가 GPU 메모리를 미리 차지하지 않도록 설정 (GPU는 임베딩·vLLM이 사용)
    os.environ["XLA_PYTHON_CLIENT_PREALLOCATE"] = "false"
    os.environ["TF_FORCE_GPU_ALLOW_GROWTH"] = "true"
    os.environ["JAX_PLATFORMS"] = "cpu"
    # 주피터/코랩의 sys.stdout·stderr는 파일이 아니라 .fileno()가 오류를 낼 수 있다 (vLLM 적재 중 호출됨).
    # fileno()가 항상 표준 번호(1, 2)를 돌려주도록 덮어쓴다.
    sys.stdout.fileno = lambda: 1
    sys.stderr.fileno = lambda: 2


def _optional_dev_database():
    """개발자 계정 연결. .env에 DB_USER·DB_PASSWORD가 없으면 None (설정 등록만 못 함)."""
    try:
        return DatabaseConnectionManager.from_settings(DatabaseSettings.from_env("DB_USER", "DB_PASSWORD"))
    except ValueError:
        return None


def build_services(chunk_config: Optional[ChunkConfig] = None,
                   embedding_config: Optional[EmbeddingConfig] = None,
                   related_config: Optional[RelatedNewsConfig] = None,
                   generation_config: Optional[GenerationConfig] = None,
                   ask_config: Optional[AskConfig] = None,
                   check_configs: bool = True) -> Services:
    """모든 객체를 만들어 연결한다. 설정을 바꾸려면 설정 객체를 넘긴다. 예: build_services(ChunkConfig(max_tokens=400))

    check_configs=False면 설정 ID 확인을 건너뛴다. 새 설정을 등록할 때 쓴다:
        services = build_services(..., check_configs=False)
        services.registry.register()     # 개발자 계정(DB_USER)으로 등록
    """
    chunk_config = chunk_config or ChunkConfig()
    embedding_config = embedding_config or EmbeddingConfig()
    related_config = related_config or RelatedNewsConfig()
    generation_config = generation_config or GenerationConfig()
    ask_config = ask_config or AskConfig()

    configure_runtime()
    database = DatabaseConnectionManager.from_settings(DatabaseSettings.from_env())

    # 1) 답변 생성기: vLLM 엔진을 먼저 적재한다 (노트북 CELL 20 순서. 첫 질문에 적재 시간이 섞이지 않게)
    generator = RAGGenerator(generation_config)
    generator.load()

    # 2) 임베딩 모델 하나를 청킹·임베딩·질문 검색이 공유한다
    model = create_model()
    profile = read_model_profile(model)

    # 3) 현재 설정이 DB에 등록되어 있는지 확인 (없으면 오류, 개발자가 register()로 등록)
    registry = ConfigRegistry(database, chunk_config, embedding_config, profile,
                              dev_database=_optional_dev_database())
    if check_configs:
        registry.check()

    # 4) 근거 수집 파이프라인
    store = PostgresArticleStore(database, registry)
    pipeline = EvidencePipeline(
        source=NaverNewsSource(generator, related_config, question_log=QuestionLog(database)),
        chunker=ArticleChunker(model, chunk_config),
        embedder=ChunkEmbedder(model, embedding_config),
        repository=store,
        cleaners=[],                                       # 필요하면 정제 함수 추가
    )

    # 5) 검색·답변·판정. 서비스에는 벡터 검색만 연결한다 (키워드·하이브리드는 아직 연결하지 않음)
    searcher = VectorSearchManager(model, database)
    answer_service = AnswerService(pipeline, searcher, generator, ClaimJudge(generator), ask_config)

    # 6) 작업 큐와 웹 앱
    jobs = JobManager(answer_service, ask_config)
    web_app = create_app(jobs, ask_config)

    return Services(generator=generator, model=model, registry=registry, store=store, pipeline=pipeline,
                    searcher=searcher, answer_service=answer_service, jobs=jobs, web_app=web_app,
                    configs={"chunk": chunk_config, "embedding": embedding_config, "related": related_config,
                             "generation": generation_config, "ask": ask_config})


def serve(services: Services, port: int = 8000, ngrok_token: Optional[str] = None):
    """웹 서버를 별도 스레드로 띄우고 ngrok 주소를 연 뒤, 메인 스레드에서 작업을 처리한다 (블로킹).
    셀의 ■ 중지 버튼(KeyboardInterrupt)을 누르면 서버와 터널을 정리하고 끝난다."""
    global _current_server
    import uvicorn
    from pyngrok import conf, ngrok

    # 셀을 다시 실행했을 때 이전 서버가 남아 있으면 종료시켜 포트 충돌을 막는다
    if _current_server is not None:
        _current_server.should_exit = True
        time.sleep(1)

    # uvicorn 서버는 별도 스레드에서 실행 (메인 스레드는 GPU 워커용으로 비워 둠)
    server = uvicorn.Server(uvicorn.Config(services.web_app, host="0.0.0.0", port=port, log_level="warning"))
    _current_server = server
    threading.Thread(target=server.run, daemon=True).start()

    # 설정 파일(ngrok.yml)에 저장하지 않고, 실행할 때 .env의 토큰을 바로 넘긴다
    conf.get_default().auth_token = ngrok_token or os.getenv("NGROK_TOKEN")
    for t in ngrok.get_tunnels():                            # 기존 터널이 있으면 모두 닫고 새로 연결
        ngrok.disconnect(t.public_url)
    tunnel = ngrok.connect(port)
    print("접속 주소:", tunnel.public_url)
    print("서버 실행 중입니다. 이 셀은 계속 실행 상태로 두세요. 종료하려면 셀의 ■ 중지 버튼을 누르세요.")

    # GPU 작업(임베딩·vLLM 생성)은 모델을 적재한 메인 스레드에서 처리한다.
    try:
        services.jobs.run_worker()     # 여기서 블로킹: 셀이 계속 실행 상태로 유지됨
    except KeyboardInterrupt:          # ■ 중지 버튼을 누르면 정상 종료 경로로 진입
        pass
    finally:
        server.should_exit = True      # uvicorn 서버 종료 신호
        try:
            ngrok.disconnect(tunnel.public_url)
        except Exception:
            pass
        print("서버를 종료했습니다.")
