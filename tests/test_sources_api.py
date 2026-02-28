from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    mock_retriever = MagicMock()
    mock_retriever.vectorstore.health_check.return_value = True
    mock_retriever.vectorstore.list_sources.return_value = [
        {"source_path": "/docs/a.txt", "doc_type": "manual", "chunk_count": 5},
        {"source_path": "/docs/b.pdf", "doc_type": "paper", "chunk_count": 12},
    ]
    mock_generator = MagicMock()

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


def test_list_sources(client):
    resp = client.get("/sources")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 2
    assert data[0]["source_path"] == "/docs/a.txt"
    assert data[0]["chunk_count"] == 5
    assert data[1]["doc_type"] == "paper"


def test_delete_source(client):
    resp = client.delete("/sources/docs/a.txt")
    assert resp.status_code == 204


def test_health_ready(client):
    resp = client.get("/health/ready")
    assert resp.status_code == 200
    data = resp.json()
    assert data["ready"] is True
    assert data["chroma"] is True
    assert data["models"] is True
