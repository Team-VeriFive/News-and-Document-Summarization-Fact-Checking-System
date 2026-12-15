# DB 연결 관리자와 서비스·개발자 계정 연결 (노트북의 DB 연결 두 셀)
import os
from contextlib import contextmanager

import psycopg
from pgvector.psycopg import register_vector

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
