import logging
import uuid
from datetime import datetime, timedelta

from rag.config import Settings, settings
from rag.models import Message, MessageRole

logger = logging.getLogger(__name__)


class Session:
    def __init__(self, session_id: str, max_turns: int):
        self.session_id = session_id
        self.max_turns = max_turns
        self.messages: list[Message] = []
        self.last_active: datetime = datetime.now(tz=None)

    def add_user_message(self, content: str) -> None:
        self.messages.append(Message(role=MessageRole.USER, content=content))
        self._trim()
        self.last_active = datetime.now(tz=None)

    def add_assistant_message(self, content: str) -> None:
        self.messages.append(Message(role=MessageRole.ASSISTANT, content=content))
        self._trim()
        self.last_active = datetime.now(tz=None)

    def _trim(self) -> None:
        max_messages = self.max_turns * 2
        if len(self.messages) > max_messages:
            self.messages = self.messages[-max_messages:]

    def get_history(self) -> list[Message]:
        """Return all messages except the most recent user message (the current query)."""
        if self.messages:
            return list(self.messages[:-1])
        return []

    def is_expired(self, ttl_minutes: int) -> bool:
        return datetime.now(tz=None) - self.last_active > timedelta(minutes=ttl_minutes)


class SessionManager:
    def __init__(self, cfg: Settings | None = None):
        self.cfg = cfg or settings
        self._sessions: dict[str, Session] = {}

    def get_or_create(self, session_id: str = "") -> Session:
        self._cleanup_expired()
        if session_id and session_id in self._sessions:
            return self._sessions[session_id]
        new_id = session_id or uuid.uuid4().hex[:16]
        session = Session(new_id, max_turns=self.cfg.session_max_turns)
        self._sessions[new_id] = session
        return session

    def _cleanup_expired(self) -> None:
        expired = [
            sid for sid, s in self._sessions.items()
            if s.is_expired(self.cfg.session_ttl_minutes)
        ]
        for sid in expired:
            del self._sessions[sid]
            logger.info("Expired session %s", sid)
