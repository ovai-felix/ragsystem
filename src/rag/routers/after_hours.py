"""After-hours router — REST endpoints for after-hours voice agent (UC5)."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from rag.auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/agent/after-hours", tags=["after-hours"])

# Module-level after-hours use case (initialized in server lifespan)
_after_hours_uc = None


def get_after_hours_uc():
    global _after_hours_uc
    if _after_hours_uc is None:
        raise HTTPException(status_code=503, detail="After-hours service not initialized")
    return _after_hours_uc


def set_after_hours_uc(uc) -> None:
    global _after_hours_uc
    _after_hours_uc = uc


# --- Request/Response models ---


class AfterHoursCallRequest(BaseModel):
    transcript: str
    phone: str = ""
    vertical: str = "autotrader"


class AfterHoursCallResponse(BaseModel):
    call_id: str
    intent: str = ""
    priority: str = "normal"
    topic: str = ""
    result: dict = Field(default_factory=dict)
    timestamp: str = ""
    steps: list = Field(default_factory=list)


class BusinessHoursResponse(BaseModel):
    start: str = ""
    end: str = ""
    weekend_open: bool = False


class AfterHoursStatusResponse(BaseModel):
    is_after_hours: bool = False
    timezone: str = ""
    business_hours: BusinessHoursResponse = Field(default_factory=BusinessHoursResponse)
    escalation_phone: str = ""


class CallSummaryResponse(BaseModel):
    call_id: str = ""
    phone: str = ""
    intent: str = ""
    triage_priority: str = "normal"
    summary: str = ""
    resolution: str = ""
    escalated: bool = False
    crm_logged: bool = False
    timestamp: str = ""


class MorningReportResponse(BaseModel):
    report_date: str = ""
    total_calls: int = 0
    resolved_count: int = 0
    captured_count: int = 0
    escalated_count: int = 0
    highlights: list[str] = Field(default_factory=list)
    action_items: list[str] = Field(default_factory=list)
    calls: list[CallSummaryResponse] = Field(default_factory=list)
    generated_at: str = ""
    steps: list = Field(default_factory=list)


# --- Endpoints ---


@router.post("/call", response_model=AfterHoursCallResponse)
async def after_hours_call(
    req: AfterHoursCallRequest,
    current_user: str = Depends(get_current_user),
):
    """Process an after-hours call."""
    uc = get_after_hours_uc()
    result = await uc.handle_call(req.transcript, req.phone, vertical=req.vertical)
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return result


@router.post("/call/stream")
async def after_hours_call_stream(
    req: AfterHoursCallRequest,
    current_user: str = Depends(get_current_user),
):
    """Process an after-hours call with SSE streaming step events."""
    uc = get_after_hours_uc()

    async def event_stream():
        async for event in uc.handle_call_stream(req.transcript, req.phone, vertical=req.vertical):
            yield f"data: {json.dumps(event, default=str)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/status", response_model=AfterHoursStatusResponse)
async def after_hours_status(
    current_user: str = Depends(get_current_user),
):
    """Get current after-hours status."""
    uc = get_after_hours_uc()
    return await uc.get_status()


# Morning report lives at /agent/morning-report for cleaner URL
morning_router = APIRouter(prefix="/agent", tags=["after-hours"])


@morning_router.get("/morning-report", response_model=MorningReportResponse)
async def morning_report(
    date: str = Query(default="", description="Report date (YYYY-MM-DD), defaults to today"),
    current_user: str = Depends(get_current_user),
):
    """Generate a morning report for after-hours calls."""
    uc = get_after_hours_uc()
    return await uc.generate_morning_report(date=date)
