"""Tests for phone service, webhook validation, and router endpoints."""

import hashlib
import hmac
import json
from unittest.mock import AsyncMock, patch

import pytest
from httpx import Response

from rag.models import PhoneCallRequest, PhoneCallStatus
from rag.voice.phone import PhoneService


# --- PhoneService unit tests ---


@pytest.fixture
def phone_service():
    return PhoneService(api_key="test-key", base_url="https://api.elevenlabs.io/v1/convai")


@pytest.mark.asyncio
async def test_create_agent(phone_service):
    mock_resp = Response(200, json={"agent_id": "agent_123"})
    with patch.object(phone_service._client, "post", new_callable=AsyncMock, return_value=mock_resp):
        agent_id = await phone_service.create_agent(
            system_prompt="You are a helpful assistant.",
            voice_id="voice_abc",
            webhook_url="https://example.com/chat",
        )
    assert agent_id == "agent_123"


@pytest.mark.asyncio
async def test_create_agent_failure(phone_service):
    mock_resp = Response(500, json={"error": "server error"})
    with patch.object(phone_service._client, "post", new_callable=AsyncMock, return_value=mock_resp):
        with pytest.raises(Exception, match="Failed to create agent"):
            await phone_service.create_agent(
                system_prompt="test",
                voice_id="v1",
                webhook_url="https://example.com/chat",
            )


@pytest.mark.asyncio
async def test_get_agent(phone_service):
    mock_resp = Response(200, json={"agent_id": "agent_123", "config": {}})
    with patch.object(phone_service._client, "get", new_callable=AsyncMock, return_value=mock_resp):
        result = await phone_service.get_agent("agent_123")
    assert result["agent_id"] == "agent_123"


@pytest.mark.asyncio
async def test_initiate_call(phone_service):
    mock_resp = Response(200, json={"conversation_id": "conv_456"})
    with patch.object(phone_service._client, "post", new_callable=AsyncMock, return_value=mock_resp):
        result = await phone_service.initiate_call(
            agent_id="agent_123",
            phone_number_id="pn_789",
            to_number="+11234567890",
        )
    assert result["conversation_id"] == "conv_456"
    assert result["success"] is True


@pytest.mark.asyncio
async def test_initiate_call_failure(phone_service):
    mock_resp = Response(400, json={"error": "bad request"})
    with patch.object(phone_service._client, "post", new_callable=AsyncMock, return_value=mock_resp):
        with pytest.raises(Exception, match="Failed to initiate call"):
            await phone_service.initiate_call(
                agent_id="agent_123",
                phone_number_id="pn_789",
                to_number="+1invalid",
            )


@pytest.mark.asyncio
async def test_get_conversation(phone_service):
    mock_resp = Response(
        200,
        json={
            "status": "done",
            "transcript": [
                {"role": "agent", "message": "Hello", "time_in_call_secs": 0},
                {"role": "user", "message": "Hi", "time_in_call_secs": 2},
            ],
            "metadata": {"call_duration_secs": 30.5},
        },
    )
    with patch.object(phone_service._client, "get", new_callable=AsyncMock, return_value=mock_resp):
        result = await phone_service.get_conversation("conv_456")

    assert result["status"] == "done"
    assert len(result["transcript"]) == 2
    assert result["duration_seconds"] == 30.5


@pytest.mark.asyncio
async def test_get_conversation_failure(phone_service):
    mock_resp = Response(404, json={"error": "not found"})
    with patch.object(phone_service._client, "get", new_callable=AsyncMock, return_value=mock_resp):
        with pytest.raises(Exception, match="Failed to get conversation"):
            await phone_service.get_conversation("conv_nonexistent")


# --- Webhook validation tests ---


def test_validate_webhook_valid():
    secret = "my-secret"
    body = b'{"event": "call_started"}'
    sig = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

    headers = {"x-elevenlabs-signature": sig}
    assert PhoneService.validate_webhook(headers, body, secret) is True


def test_validate_webhook_invalid_signature():
    headers = {"x-elevenlabs-signature": "badsig"}
    body = b'{"event": "call_started"}'
    assert PhoneService.validate_webhook(headers, body, "my-secret") is False


def test_validate_webhook_missing_signature():
    headers = {}
    body = b'{"event": "call_started"}'
    assert PhoneService.validate_webhook(headers, body, "my-secret") is False


def test_validate_webhook_empty_secret():
    headers = {"x-elevenlabs-signature": "something"}
    body = b'{"event": "call_started"}'
    assert PhoneService.validate_webhook(headers, body, "") is False


# --- Pydantic model tests ---


def test_phone_call_request_defaults():
    req = PhoneCallRequest(phone_number="+11234567890")
    assert req.phone_number == "+11234567890"
    assert req.voice_id == ""
    assert "RAG assistant" in req.greeting


def test_phone_call_request_custom():
    req = PhoneCallRequest(
        phone_number="+44123456",
        voice_id="v1",
        greeting="Hi there!",
    )
    assert req.voice_id == "v1"
    assert req.greeting == "Hi there!"


def test_phone_call_status_defaults():
    status = PhoneCallStatus(call_id="c1")
    assert status.call_id == "c1"
    assert status.conversation_id == ""
    assert status.status == ""
    assert status.duration_seconds == 0.0
    assert status.transcript == []


def test_phone_call_status_full():
    status = PhoneCallStatus(
        call_id="c1",
        conversation_id="conv_1",
        status="done",
        duration_seconds=45.2,
        transcript=[{"role": "agent", "message": "Hello", "time_in_call_secs": 0}],
    )
    assert status.status == "done"
    assert status.duration_seconds == 45.2
    assert len(status.transcript) == 1


# --- Router tests (standalone app to avoid heavy rag.server imports) ---


@pytest.fixture
def client():
    """Create a test client with a minimal FastAPI app using only the phone router."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from rag.auth import get_current_user
    from rag.routers.phone import router, get_phone_service

    mock_ps = AsyncMock()

    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: "testuser"
    app.dependency_overrides[get_phone_service] = lambda: mock_ps

    yield TestClient(app), mock_ps

    app.dependency_overrides.clear()


def test_phone_config_no_agent(client):
    test_client, _ = client
    with patch("rag.routers.phone.settings") as mock_settings:
        mock_settings.elevenlabs_phone_agent_id = ""
        mock_settings.elevenlabs_api_key = ""
        mock_settings.elevenlabs_phone_number = ""
        resp = test_client.get("/phone/config")
    assert resp.status_code == 200
    data = resp.json()
    assert data["available"] is False


def test_phone_config_with_agent(client):
    test_client, _ = client
    with patch("rag.routers.phone.settings") as mock_settings:
        mock_settings.elevenlabs_phone_agent_id = "agent_123"
        mock_settings.elevenlabs_api_key = "key_abc"
        mock_settings.elevenlabs_phone_number = "+15551234"
        resp = test_client.get("/phone/config")
    assert resp.status_code == 200
    data = resp.json()
    assert data["available"] is True
    assert data["phone_number"] == "+15551234"


def test_initiate_call_success(client):
    test_client, mock_ps = client
    mock_ps.initiate_call = AsyncMock(return_value={"conversation_id": "conv_1", "success": True})
    with patch("rag.routers.phone.settings") as mock_settings:
        mock_settings.elevenlabs_phone_agent_id = "agent_123"
        mock_settings.elevenlabs_phone_number_id = "pn_789"
        with patch("rag.routers.phone.record_usage"):
            resp = test_client.post("/phone/call", json={"phone_number": "+11234567890"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["conversation_id"] == "conv_1"
    assert data["status"] == "queued"


def test_initiate_call_no_agent(client):
    test_client, mock_ps = client
    with patch("rag.routers.phone.settings") as mock_settings:
        mock_settings.elevenlabs_phone_agent_id = ""
        mock_settings.elevenlabs_phone_number_id = "pn_789"
        resp = test_client.post("/phone/call", json={"phone_number": "+11234567890"})
    assert resp.status_code == 503


def test_call_status_success(client):
    test_client, mock_ps = client
    mock_ps.get_conversation = AsyncMock(
        return_value={
            "status": "in-progress",
            "duration_seconds": 10.0,
            "transcript": [{"role": "agent", "message": "Hello", "time_in_call_secs": 0}],
        }
    )
    resp = test_client.get("/phone/status/conv_1")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "in-progress"
    assert data["duration_seconds"] == 10.0


def test_webhook_no_secret(client):
    test_client, _ = client
    with patch("rag.routers.phone.settings") as mock_settings:
        mock_settings.elevenlabs_webhook_secret = ""
        mock_settings.elevenlabs_phone_agent_id = "agent_123"
        with patch("rag.routers.phone.record_usage"):
            resp = test_client.post(
                "/phone/webhook",
                json={"event": "call_started"},
            )
    assert resp.status_code == 200
    assert resp.json()["agent_id"] == "agent_123"


def test_webhook_invalid_signature(client):
    test_client, _ = client
    with patch("rag.routers.phone.settings") as mock_settings:
        mock_settings.elevenlabs_webhook_secret = "my-secret"
        resp = test_client.post(
            "/phone/webhook",
            json={"event": "call_started"},
            headers={"x-elevenlabs-signature": "bad-sig"},
        )
    assert resp.status_code == 401
