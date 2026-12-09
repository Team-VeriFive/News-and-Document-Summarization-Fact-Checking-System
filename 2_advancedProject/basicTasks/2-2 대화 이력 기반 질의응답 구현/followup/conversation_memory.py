"""세션별 대화 이력을 최근 N턴 슬라이딩 윈도우로 관리한다."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Turn:
    user_question: str
    standalone_question: str = ""
    answer: str = ""
    retrieved_doc_ids: list[str] = field(default_factory=list)

    def render(self) -> str:
        lines = [f"사용자: {self.user_question}"]
        if self.answer:
            lines.append(f"챗봇: {self.answer}")
        return "\n".join(lines)


class ConversationMemory:
    """한 세션의 대화 이력. 최근 max_turns턴만 유지한다."""

    def __init__(self, max_turns: int = 5) -> None:
        if max_turns < 1:
            raise ValueError("max_turns는 1 이상이어야 합니다")
        self.max_turns = max_turns
        self._turns: list[Turn] = []

    @property
    def turns(self) -> list[Turn]:
        return list(self._turns)

    def add_turn(self, turn: Turn) -> None:
        self._turns.append(turn)
        if len(self._turns) > self.max_turns:
            self._turns = self._turns[-self.max_turns :]

    def clear(self) -> None:
        self._turns = []

    def history_text(self) -> str:
        """재작성 프롬프트에 넣을 이력 문자열. 오래된 순서."""
        return "\n".join(turn.render() for turn in self._turns)

    def last_doc_ids(self) -> list[str]:
        """직전 턴 검색 문서 ID. 검색 가산점에 사용할 수 있다."""
        if not self._turns:
            return []
        return list(self._turns[-1].retrieved_doc_ids)


class SessionStore:
    """세션 ID를 ConversationMemory에 매핑한다."""

    def __init__(self, max_turns: int = 5) -> None:
        self.max_turns = max_turns
        self._sessions: dict[str, ConversationMemory] = {}

    def get(self, session_id: str) -> ConversationMemory:
        if session_id not in self._sessions:
            self._sessions[session_id] = ConversationMemory(self.max_turns)
        return self._sessions[session_id]

    def reset(self, session_id: str) -> None:
        self._sessions.pop(session_id, None)
