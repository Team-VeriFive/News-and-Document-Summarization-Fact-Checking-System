"""시험용 가짜 객체. 실제 DB·모델 없이 각 계층을 시험한다."""
from contextlib import contextmanager
from types import SimpleNamespace

import numpy as np


class FakeTokenizer:
    """글자 하나 = 토큰 하나인 토크나이저."""
    name_or_path = "fake/tokenizer"

    def __init__(self, model_max_length=60):
        self.model_max_length = model_max_length

    def encode(self, text, add_special_tokens=False):
        ids = [ord(c) for c in text]
        return [0] + ids + [0] if add_special_tokens else ids

    def decode(self, ids, skip_special_tokens=True):
        return "".join(chr(i) for i in ids if i or not skip_special_tokens)

    def num_special_tokens_to_add(self, pair=False):
        return 2


class FakeEmbeddingModel:
    """SentenceTransformer 대역. 같은 텍스트에는 항상 같은 벡터를 낸다 (글자 코드를 4칸에 나눠 센 값)."""

    def __init__(self, max_seq_length=40, model_max_length=60, dimension=4):
        self.tokenizer = FakeTokenizer(model_max_length)
        self.max_seq_length = max_seq_length
        self.dimension = dimension
        self.encode_calls = []

    def __getitem__(self, index):
        return SimpleNamespace(auto_model=SimpleNamespace(config=SimpleNamespace(_name_or_path="fake/model")))

    def parameters(self):
        return iter([SimpleNamespace(dtype="torch.float16")])

    def get_sentence_embedding_dimension(self):
        return self.dimension

    def encode(self, texts, batch_size=32, show_progress_bar=False, convert_to_numpy=True):
        self.encode_calls.append({"texts": list(texts), "batch_size": batch_size})
        rows = []
        for text in texts:
            row = np.ones(self.dimension, dtype="float64")
            for c in text:
                row[ord(c) % self.dimension] += 1
            rows.append(row)
        return np.array(rows, dtype="float64").reshape(len(rows), self.dimension)


class FakeCursor:
    """실행한 SQL을 기록하고, 미리 정한 결과를 순서대로 돌려준다.

    results: execute() 호출마다 꺼낼 결과 목록. 각 항목은 fetchone/fetchall이 돌려줄 값.
             항목이 함수이면 (sql, params)를 받아 결과를 만든다.
    """

    def __init__(self, results=None, fail=None):
        self.results = list(results or [])
        self.fail = fail
        self.executed = []      # [(sql, params)]
        self._current = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, sql, params=None):
        if self.fail:
            raise self.fail
        self.executed.append((" ".join(sql.split()), params))
        result = self.results.pop(0) if self.results else None
        self._current = result(sql, params) if callable(result) else result

    def executemany(self, sql, rows):
        self.executed.append((" ".join(sql.split()), list(rows)))

    def fetchone(self):
        return self._current

    def fetchall(self):
        return self._current or []


class FakeConnection:
    def __init__(self, cursor):
        self._cursor = cursor

    def cursor(self):
        return self._cursor


class FakeDatabase:
    """DatabaseConnectionManager 대역. connect()가 같은 가짜 커서를 쓰는 연결을 준다."""

    def __init__(self, results=None, fail=None):
        self.cursor = FakeCursor(results, fail)
        self.connect_count = 0

    @contextmanager
    def connect(self):
        self.connect_count += 1
        yield FakeConnection(self.cursor)

    def sqls(self):
        return [sql for sql, _ in self.cursor.executed]
