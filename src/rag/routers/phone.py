"""Phone call endpoints — outbound calls, status polling, inbound webhooks."""

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Request

from rag.auth import get_current_user
from rag.config import settings
from rag.models import PhoneCallRequest, PhoneCallStatus
from rag.voice.usage import record_usage

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/phone", tags=["phone"])


def get_phone_service():
    from rag.server import phone_service

    if phone_service is None:
        raise HTTPException(503, "Phone service unavailable")
    return phone_service


# --- POST /phone/call ---


@router.post("/call")
async def initiate_call(
    req: PhoneCallRequest,
    current_user: str = Depends(get_current_user),
    ps=Depends(get_phone_service),
):
    """Initiate an outbound phone call to the given number."""
    if not settings.elevenlabs_phone_number_id:
        raise HTTPException(503, "Phone number not configured")

    # Resolve vertical to agent_id
    agent_id = settings.elevenlabs_phone_agent_id  # default
    if req.vertical and settings.elevenlabs_phone_agent_ids:
        try:
            agent_map = json.loads(settings.elevenlabs_phone_agent_ids)
            agent_id = agent_map.get(req.vertical, agent_id)
        except (json.JSONDecodeError, TypeError):
            pass

    if not agent_id:
        raise HTTPException(503, "Phone agent not configured")

    logger.info("Initiating call with agent=%s (vertical=%s)", agent_id, req.vertical or "default")

    try:
        result = await ps.initiate_call(
            agent_id=agent_id,
            phone_number_id=settings.elevenlabs_phone_number_id,
            to_number=req.phone_number,
        )
    except Exception as e:
        logger.error("Failed to initiate call: %s", e)
        raise HTTPException(502, f"Failed to initiate call: {e}") from e

    record_usage(
        username=current_user,
        endpoint="phone_call",
        provider="elevenlabs_phone",
    )

    return {
        "call_id": result.get("conversation_id", ""),
        "conversation_id": result.get("conversation_id", ""),
        "status": "queued",
    }


# --- GET /phone/status/{conversation_id} ---


@router.get("/status/{conversation_id}", response_model=PhoneCallStatus)
async def call_status(
    conversation_id: str,
    current_user: str = Depends(get_current_user),
    ps=Depends(get_phone_service),
):
    """Get the current status and transcript of a phone call."""
    try:
        conv = await ps.get_conversation(conversation_id)
    except Exception as e:
        logger.error("Failed to get call status: %s", e)
        raise HTTPException(502, f"Failed to get call status: {e}") from e

    return PhoneCallStatus(
        call_id=conversation_id,
        conversation_id=conversation_id,
        status=conv.get("status", "unknown"),
        duration_seconds=conv.get("duration_seconds", 0.0),
        transcript=conv.get("transcript", []),
    )


# --- POST /phone/webhook ---


@router.post("/webhook")
async def inbound_webhook(request: Request):
    """Handle inbound call webhooks from ElevenLabs (no JWT — HMAC validated)."""
    from rag.voice.phone import PhoneService

    body = await request.body()
    headers = dict(request.headers)

    if settings.elevenlabs_webhook_secret:
        if not PhoneService.validate_webhook(headers, body, settings.elevenlabs_webhook_secret):
            raise HTTPException(401, "Invalid webhook signature")

    logger.info("Inbound call webhook received")

    record_usage(
        username="inbound",
        endpoint="phone_webhook",
        provider="elevenlabs_phone",
    )

    return {
        "agent_id": settings.elevenlabs_phone_agent_id,
    }


# --- GET /phone/config ---


@router.get("/config")
async def phone_config(
    current_user: str = Depends(get_current_user),
):
    """Get phone service configuration and availability."""
    available = bool(
        settings.elevenlabs_phone_agent_id
        and settings.elevenlabs_api_key
    )

    agent_ids = {}
    if settings.elevenlabs_phone_agent_ids:
        try:
            agent_ids = json.loads(settings.elevenlabs_phone_agent_ids)
        except (json.JSONDecodeError, TypeError):
            pass

    return {
        "agent_id": settings.elevenlabs_phone_agent_id,
        "agent_ids": agent_ids,
        "phone_number": settings.elevenlabs_phone_number,
        "available": available,
    }
