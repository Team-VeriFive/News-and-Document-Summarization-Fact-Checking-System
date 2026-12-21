# DB 연결 관리자와 서비스·개발자 계정 연결 (노트북의 DB 연결 두 셀)
import os
import threading                          # 추가: 풀을 한 번만 만들기 위한 잠금
from contextlib import contextmanager

import psycopg
from pgvector.psycopg import register_vector
from psycopg_pool import ConnectionPool   # 추가: 연결 재사용(연결 풀)

class DatabaseConnectionManager:

    def __init__(self, host, dbname, user, password):
        self.__connection_info = {
            "host": host,
            "dbname": dbname,
            "user": user,
            "password": password,
            "sslmode": "require"
        }
        self.__pool = None                   # 추가: 연결 풀 (처음 connect() 때 만듦)
        self.__pool_lock = threading.Lock()  # 추가: 두 스레드가 동시에 풀을 만들지 않게 함

    @contextmanager
    def connect(self):
        # 변경: 매번 새 연결을 여는 대신 연결 풀에서 꺼내 쓰고 돌려줍니다.
        #       블록이 끝나면 commit(오류 시 rollback)하는 동작은 기존과 같습니다.
        with self.__pool_lock:
            if self.__pool is None:
                self.__pool = ConnectionPool(
                    kwargs=self.__connection_info,          # 접속 정보 (기존과 같음)
                    min_size=1, max_size=4,                 # 평소 1개 유지, 동시에 쓰면 4개까지
                    configure=register_vector,              # 새 연결마다 pgvector 타입 등록 (기존과 같음)
                    check=ConnectionPool.check_connection,  # 꺼낼 때 연결 확인 (Neon이 닫은 연결이면 새로 연결)
                    open=True,                              # 만들면서 바로 열기 (지정하지 않으면 경고, 이후 버전은 기본값 False)
                )
        with self.__pool.connection() as conn:
            yield conn


# 접속 정보는 import할 때 환경 변수에서 읽습니다. run.ipynb에서 .env를 먼저 읽은 뒤 import해야 합니다.
DATABASE = DatabaseConnectionManager(
    host=os.getenv("DB_HOST"),
    dbname=os.getenv("DB_NAME"),
    user=os.getenv("DB_SERVICE_USER"),
    password=os.getenv("DB_SERVICE_PASSWORD")
)

# 변경: 개발자 계정 연결. 설정 등록(add_configs, CELL 12)에만 사용합니다.
DEV_DATABASE = DatabaseConnectionManager(
    host=os.getenv("DB_HOST"),
    dbname=os.getenv("DB_NAME"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD")
)
