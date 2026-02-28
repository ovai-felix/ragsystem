import io
import zipfile
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from rag.models import IngestionResult


@pytest.fixture
def client():
    mock_retriever = MagicMock()
    mock_retriever.vectorstore.health_check.return_value = True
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


def test_ingest_single_file(client):
    mock_result = IngestionResult(
        files_processed=1, chunks_created=5, elapsed_seconds=1.2
    )
    with patch("rag.routers.ingest.run_ingestion", return_value=mock_result):
        resp = client.post(
            "/ingest",
            files={"file": ("test.txt", b"Hello world", "text/plain")},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["filename"] == "test.txt"
    assert data["chunks_created"] == 5


def test_ingest_unsupported_type(client):
    resp = client.post(
        "/ingest",
        files={"file": ("test.exe", b"binary", "application/octet-stream")},
    )
    assert resp.status_code == 400


def test_ingest_bulk_zip(client):
    # Create a zip with a text file
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("doc.txt", "Hello from zip")
    buf.seek(0)

    mock_result = IngestionResult(
        files_processed=1, chunks_created=3, elapsed_seconds=0.5
    )
    with patch("rag.routers.ingest.run_ingestion", return_value=mock_result):
        resp = client.post(
            "/ingest/bulk",
            files={"file": ("docs.zip", buf.read(), "application/zip")},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["chunks_created"] == 3


def test_ingest_bulk_not_zip(client):
    resp = client.post(
        "/ingest/bulk",
        files={"file": ("docs.tar.gz", b"data", "application/gzip")},
    )
    assert resp.status_code == 400
