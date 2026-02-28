from datetime import timedelta

from rag.config import Settings
from rag.models import MessageRole
from rag.session import Session, SessionManager


def test_create_new_session():
    mgr = SessionManager(Settings(session_max_turns=10, session_ttl_minutes=30))
    session = mgr.get_or_create("")
    assert len(session.session_id) == 16
    assert session.messages == []


def test_get_existing_session():
    mgr = SessionManager(Settings(session_max_turns=10, session_ttl_minutes=30))
    s1 = mgr.get_or_create("test-session")
    s1.add_user_message("hello")
    s2 = mgr.get_or_create("test-session")
    assert s1 is s2
    assert len(s2.messages) == 1


def test_session_trimming():
    session = Session("test", max_turns=2)
    # Add 5 turns (10 messages), should keep last 4
    for i in range(5):
        session.add_user_message(f"user {i}")
        session.add_assistant_message(f"assistant {i}")
    assert len(session.messages) == 4
    assert session.messages[0].content == "user 3"
    assert session.messages[-1].content == "assistant 4"


def test_session_expiry():
    mgr = SessionManager(Settings(session_max_turns=10, session_ttl_minutes=30))
    old = mgr.get_or_create("old-session")
    from datetime import datetime
    old.last_active = datetime.now(tz=None) - timedelta(minutes=31)

    # Accessing a different session triggers cleanup
    mgr.get_or_create("new-session")
    assert "old-session" not in mgr._sessions
    assert "new-session" in mgr._sessions


def test_get_history_excludes_current():
    session = Session("test", max_turns=10)
    session.add_user_message("first question")
    session.add_assistant_message("first answer")
    session.add_user_message("second question")

    history = session.get_history()
    assert len(history) == 2
    assert history[0].content == "first question"
    assert history[1].content == "first answer"
    # Current query ("second question") is NOT in history
    assert all(m.content != "second question" for m in history)


def test_get_history_empty():
    session = Session("test", max_turns=10)
    assert session.get_history() == []


def test_message_ordering():
    session = Session("test", max_turns=10)
    session.add_user_message("q1")
    session.add_assistant_message("a1")
    session.add_user_message("q2")
    session.add_assistant_message("a2")

    assert session.messages[0].role == MessageRole.USER
    assert session.messages[1].role == MessageRole.ASSISTANT
    assert session.messages[2].role == MessageRole.USER
    assert session.messages[3].role == MessageRole.ASSISTANT


def test_create_with_provided_id():
    mgr = SessionManager(Settings(session_max_turns=10, session_ttl_minutes=30))
    session = mgr.get_or_create("my-custom-id")
    assert session.session_id == "my-custom-id"
