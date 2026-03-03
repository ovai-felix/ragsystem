"""Intake router — REST endpoints for document intake & qualification (UC4)."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from rag.auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/agent/intake", tags=["intake"])

# Module-level intake use case (initialized in server lifespan)
_intake_uc = None


def get_intake_uc():
    global _intake_uc
    if _intake_uc is None:
        raise HTTPException(status_code=503, detail="Intake service not initialized")
    return _intake_uc


def set_intake_uc(uc) -> None:
    global _intake_uc
    _intake_uc = uc


# --- Request/Response models ---


class IntakeStartRequest(BaseModel):
    statement: str
    vertical: str = "autotrader"


class IntakeAnswerRequest(BaseModel):
    response: str


class IntakeScheduleRequest(BaseModel):
    slot_id: str
    contact_name: str = ""
    contact_phone: str = ""
    contact_email: str = ""


class IntakeProgressResponse(BaseModel):
    current: int = 0
    total: int = 0


class IntakeSessionResponse(BaseModel):
    session_id: str
    category: str = ""
    status: str = ""
    pending_question: str = ""
    pending_field_id: str = ""
    answers: dict = Field(default_factory=dict)
    progress: IntakeProgressResponse = Field(default_factory=IntakeProgressResponse)
    eligibility_result: str = ""
    eligibility_reasoning: str = ""
    appointment_id: str = ""
    contact_info: dict = Field(default_factory=dict)
    created_at: str = ""
    steps: list = Field(default_factory=list)


# --- Endpoints ---


@router.post("/start", response_model=IntakeSessionResponse)
async def intake_start(
    req: IntakeStartRequest,
    current_user: str = Depends(get_current_user),
):
    """Start a new intake session by classifying the caller's statement."""
    uc = get_intake_uc()
    result = await uc.start(req.statement, vertical=req.vertical)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/start/stream")
async def intake_start_stream(
    req: IntakeStartRequest,
    current_user: str = Depends(get_current_user),
):
    """Start a new intake session with SSE streaming step events."""
    uc = get_intake_uc()

    async def event_stream():
        async for event in uc.start_stream(req.statement, vertical=req.vertical):
            yield f"data: {json.dumps(event, default=str)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/{session_id}/answer", response_model=IntakeSessionResponse)
async def intake_answer(
    session_id: str,
    req: IntakeAnswerRequest,
    current_user: str = Depends(get_current_user),
):
    """Submit an answer to the current intake question."""
    uc = get_intake_uc()
    result = await uc.answer(session_id, req.response)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.post("/{session_id}/answer/stream")
async def intake_answer_stream(
    session_id: str,
    req: IntakeAnswerRequest,
    current_user: str = Depends(get_current_user),
):
    """Submit an answer with SSE streaming step events."""
    uc = get_intake_uc()

    async def event_stream():
        async for event in uc.answer_stream(session_id, req.response):
            yield f"data: {json.dumps(event, default=str)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/{session_id}/schedule", response_model=IntakeSessionResponse)
async def intake_schedule(
    session_id: str,
    req: IntakeScheduleRequest,
    current_user: str = Depends(get_current_user),
):
    """Schedule an appointment for the intake session."""
    uc = get_intake_uc()
    result = await uc.schedule(
        session_id,
        slot_id=req.slot_id,
        contact_name=req.contact_name,
        contact_phone=req.contact_phone,
        contact_email=req.contact_email,
    )
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.get("/{session_id}", response_model=IntakeSessionResponse)
async def intake_get_session(
    session_id: str,
    current_user: str = Depends(get_current_user),
):
    """Get the current state of an intake session."""
    uc = get_intake_uc()
    result = uc.get_session(session_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return result
