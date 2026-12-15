"""DB 연결 관리. 노트북의 DatabaseConnectionManager."""
from __future__ import annotations

from contextlib import contextmanager


class DatabaseConnectionManager:
    """접속 정보를 숨겨 보관하고, 요청마다 pgvector가 등록된 연결을 연다.

    connect()는 with 블록이 정상 종료되면 커밋, 예외가 나면 롤백한다 (psycopg 연결의 동작).
    """

    def __init__(self, host, dbname, user, password):
        self.__connection_info = {
            "host": host,
            "dbname": dbname,
            "user": user,
            "password": password,
            "sslmode": "require",
        }

    @classmethod
    def from_settings(cls, settings):
        """settings.DatabaseSettings로 만든다."""
        return cls(settings.host, settings.dbname, settings.user, settings.password)

    @contextmanager
    def connect(self):
        # psycopg·pgvector는 실제로 접속할 때만 불러온다 (DB 없는 환경에서도 패키지 import 가능)
        import psycopg
        from pgvector.psycopg import register_vector

        with psycopg.connect(**self.__connection_info) as conn:
            register_vector(conn)
            yield conn
