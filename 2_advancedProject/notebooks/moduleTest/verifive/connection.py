from __future__ import annotations
from .common import userdata

import psycopg
from pgvector.psycopg import register_vector
from contextlib import contextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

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

DATABASE = DatabaseConnectionManager(
    host=userdata.get("DB_HOST"),
    dbname=userdata.get("DB_NAME"),
    user=userdata.get("DB_SERVICE_USER"),
    password=userdata.get("DB_SERVICE_PASSWORD")
)

# 기존 DB의 서비스용 청킹·임베딩 설정을 사용합니다.
SERVICE_CONFIG_ID = 4
SERVICE_MODEL_ID = 3
