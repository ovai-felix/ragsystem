import json
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from rag.models import Citation, RetrievedChunk


def _make_chunk(chunk_id: str = "c1", text: str = "test content",
                score: float = 0.9) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk_id,
        text=text,
        source_path="/test.txt",
        doc_type="manual",
        score=score,
    )


@pytest.fixture
def client():
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = [_make_chunk()]
    mock_retriever.vectorstore.health_check.return_value = True

    mock_generator = MagicMock()
    mock_generator.generate.return_value = (
        "The answer.",
        [Citation(source_path="/test.txt", chunk_id="c1", snippet="test content")],
    )
    mock_generator.generate_chat.return_value = (
        "Chat answer.",
        [Citation(source_path="/test.txt", chunk_id="c1", snippet="test content")],
    )
    mock_generator.rewrite_query.return_value = "Rewritten query"
    mock_generator.check_confidence.return_value = False

    with patch("rag.server.Retriever", return_value=mock_retriever), \
         patch("rag.server.Generator", return_value=mock_generator), \
         patch("rag.server.init_db"), \
         patch("rag.server._wait_for_chromadb"):
        from rag.server import app
        from rag.auth import get_current_user
        app.dependency_overrides[get_current_user] = lambda: "test-user"
        with TestClient(app) as c:
            yield c
        app.dependency_overrides.clear()


# --- Health ---


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["chroma"] is True


# --- Single-turn /query ---


def test_query_endpoint(client):
    resp = client.post("/query", json={"query": "What is this?", "top_k": 3})
    assert resp.status_code == 200
    data = resp.json()
    assert data["answer"] == "The answer."
    assert len(data["citations"]) == 1
    assert len(data["retrieved_chunks"]) == 1
    assert "retrieval_ms" in data["timings"]


def test_query_stream_endpoint(client):
    async def mock_stream(query, chunks):
        yield "Hello "
        yield "world"

    import rag.server
    rag.server.generator.stream = mock_stream

    resp = client.post("/query/stream", json={"query": "test"})
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "text/event-stream; charset=utf-8"

    lines = [l for l in resp.text.strip().split("\n") if l.startswith("data:")]
    assert len(lines) >= 3
    first = json.loads(lines[0].replace("data: ", ""))
    assert first["type"] == "sources"
    last = json.loads(lines[-1].replace("data: ", ""))
    assert last["type"] == "done"


def test_query_validation(client):
    resp = client.post("/query", json={})
    assert resp.status_code == 422


# --- Multi-turn /chat ---


def test_chat_new_session(client):
    resp = client.post("/chat", json={"query": "What is this?"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["session_id"]  # non-empty
    assert data["answer"] == "Chat answer."
    assert len(data["citations"]) == 1
    assert data["rewritten_query"] is None  # first turn, no rewriting
    assert data["low_confidence"] is False
    assert "rewrite_ms" in data["timings"]


def test_chat_multi_turn(client):
    # Turn 1
    resp1 = client.post("/chat", json={"query": "What is product X?"})
    session_id = resp1.json()["session_id"]

    # Turn 2 — should trigger rewriting
    resp2 = client.post("/chat", json={
        "session_id": session_id,
        "query": "How do I install it?",
    })
    data = resp2.json()
    assert data["session_id"] == session_id
    assert data["rewritten_query"] == "Rewritten query"


def test_chat_low_confidence(client):
    import rag.server
    rag.server.generator.check_confidence.return_value = True  # low confidence

    resp = client.post("/chat", json={"query": "Something obscure"})
    data = resp.json()
    assert data["low_confidence"] is True


def test_chat_stream_returns_session_id(client):
    async def mock_stream_chat(query, chunks, history=None, low_confidence=False):
        yield "Streamed "
        yield "answer"

    import rag.server
    rag.server.generator.stream_chat = mock_stream_chat

    resp = client.post("/chat/stream", json={"query": "test"})
    assert resp.status_code == 200

    lines = [l for l in resp.text.strip().split("\n") if l.startswith("data:")]
    first = json.loads(lines[0].replace("data: ", ""))
    assert first["type"] == "sources"
    assert "session_id" in first
    assert first["session_id"]  # non-empty


def test_existing_query_endpoint_unchanged(client):
    """Verify /query still works exactly as before Phase 3."""
    resp = client.post("/query", json={"query": "test"})
    assert resp.status_code == 200
    data = resp.json()
    # Should NOT have chat-specific fields
    assert "session_id" not in data
    assert "rewritten_query" not in data
    assert "low_confidence" not in data
