"""질문 기록. 노트북 CELL 9 collect_articles() 안의 evaluation.questions 저장을 분리했다."""
from __future__ import annotations

_INSERT_QUESTION = "INSERT INTO evaluation.questions (question_text) VALUES (%s)"


class QuestionLog:
    """들어온 질문을 기록용으로 저장한다 (중복 허용, question_id는 DB 자동 번호, dataset_id는 비움).

    저장이 실패해도 예외를 내지 않고 알리기만 한다. 질문 처리는 계속되어야 하기 때문이다.
    """

    def __init__(self, database):
        self.__database = database

    def record(self, question):
        """저장 성공 여부를 돌려준다."""
        try:
            with self.__database.connect() as conn, conn.cursor() as cur:
                cur.execute(_INSERT_QUESTION, (question,))
            return True
        except Exception as exc:
            print(f"질문 DB 저장 실패: {exc}")
            return False
