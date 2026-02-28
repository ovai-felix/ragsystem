import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from rag.auth import (
    authenticate_user,
    create_access_token,
    create_user,
    get_current_user,
    hash_password,
    verify_password,
)


@pytest.fixture(autouse=True)
def _tmp_db(tmp_path, monkeypatch):
    """Use a temporary SQLite database for each test."""
    db_path = tmp_path / "test_users.db"
    monkeypatch.setattr("rag.config.settings.sqlite_db_path", db_path)
    from rag.db import init_db

    init_db()


def test_hash_and_verify_password():
    hashed = hash_password("secret123")
    assert verify_password("secret123", hashed) is True
    assert verify_password("wrong", hashed) is False


def test_create_and_authenticate_user():
    create_user("alice", "pass123")
    assert authenticate_user("alice", "pass123") == "alice"
    assert authenticate_user("alice", "wrong") is None
    assert authenticate_user("nobody", "pass123") is None


def test_create_duplicate_user():
    create_user("bob", "pass1")
    with pytest.raises(Exception):
        create_user("bob", "pass2")


def test_create_access_token_and_decode():
    token = create_access_token("testuser")
    assert isinstance(token, str)
    assert len(token) > 0

    from jose import jwt
    from rag.config import settings

    payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
    assert payload["sub"] == "testuser"


def test_get_current_user_valid_token():
    token = create_access_token("testuser")
    user = get_current_user(token)
    assert user == "testuser"


def test_get_current_user_invalid_token():
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc_info:
        get_current_user("bad-token")
    assert exc_info.value.status_code == 401


# --- Integration: auth endpoints via TestClient ---


@pytest.fixture
def auth_client():
    mock_retriever = MagicMock()
    mock_retriever.vectorstore.health_check.return_value = True
    mock_retriever.retrieve.return_value = []
    mock_generator = MagicMock()
    mock_generator.generate.return_value = ("answer", [])

    with patch("rag.server.Retriever", return_value=mock_retriever), \
         patch("rag.server.Generator", return_value=mock_generator), \
         patch("rag.server.init_db"):
        from rag.server import app
        with TestClient(app) as c:
            yield c


def test_register_and_login(auth_client):
    # Register
    resp = auth_client.post(
        "/auth/register",
        json={"username": "demo", "password": "demo123"},
    )
    assert resp.status_code == 201

    # Login
    resp = auth_client.post(
        "/auth/token",
        json={"username": "demo", "password": "demo123"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_bad_credentials(auth_client):
    resp = auth_client.post(
        "/auth/token",
        json={"username": "nobody", "password": "wrong"},
    )
    assert resp.status_code == 401


def test_protected_endpoint_no_token(auth_client):
    resp = auth_client.post("/query", json={"query": "test"})
    assert resp.status_code == 401


def test_protected_endpoint_with_token(auth_client):
    # Register + login
    auth_client.post(
        "/auth/register",
        json={"username": "user1", "password": "pass1"},
    )
    resp = auth_client.post(
        "/auth/token",
        json={"username": "user1", "password": "pass1"},
    )
    token = resp.json()["access_token"]

    # Access protected endpoint
    resp = auth_client.post(
        "/query",
        json={"query": "test"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200


def test_register_duplicate(auth_client):
    auth_client.post(
        "/auth/register",
        json={"username": "dup", "password": "pass"},
    )
    resp = auth_client.post(
        "/auth/register",
        json={"username": "dup", "password": "pass2"},
    )
    assert resp.status_code == 409
