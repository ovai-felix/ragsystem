"""Tests for UC5 — After-Hours Autonomous Voice Agent."""

import os
import json
import pytest
import tempfile
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch
from zoneinfo import ZoneInfo

from rag.agents.adapters.sqlite_call_store import SQLiteCallStoreAdapter
from rag.agents.llm import LLMResponse
from rag.agents.models import BusinessHoursConfig, CallSummary
from rag.agents.usecases.after_hours import AfterHoursUseCase


@pytest.fixture
def db_path():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    os.unlink(path)


@pytest.fixture
def call_store(db_path):
    return SQLiteCallStoreAdapter(db_path=db_path)


@pytest.fixture
def fake_llm():
    llm = MagicMock()
    llm.generate_raw = AsyncMock()
    return llm


@pytest.fixture
def after_hours_uc(call_store, fake_llm):
    return AfterHoursUseCase(
        call_store=call_store,
        llm=fake_llm,
        timezone="America/Los_Angeles",
        escalation_phone="+15559999999",
    )


# --- BusinessHoursConfig tests ---


class TestBusinessHoursConfig:
    def test_during_business_hours(self):
        config = BusinessHoursConfig(timezone="America/Los_Angeles")
        # Tuesday at 10:00 AM PST
        tz = ZoneInfo("America/Los_Angeles")
        weekday_morning = datetime(2026, 3, 3, 10, 0, tzinfo=tz)
        assert config.is_after_hours(weekday_morning) is False

    def test_before_business_hours(self):
        config = BusinessHoursConfig(timezone="America/Los_Angeles")
        tz = ZoneInfo("America/Los_Angeles")
        early_morning = datetime(2026, 3, 3, 7, 0, tzinfo=tz)
        assert config.is_after_hours(early_morning) is True

    def test_after_business_hours(self):
        config = BusinessHoursConfig(timezone="America/Los_Angeles")
        tz = ZoneInfo("America/Los_Angeles")
        evening = datetime(2026, 3, 3, 18, 0, tzinfo=tz)
        assert config.is_after_hours(evening) is True

    def test_weekend(self):
        config = BusinessHoursConfig(timezone="America/Los_Angeles")
        tz = ZoneInfo("America/Los_Angeles")
        # Saturday
        saturday = datetime(2026, 3, 7, 10, 0, tzinfo=tz)
        assert config.is_after_hours(saturday) is True

    def test_weekend_open(self):
        config = BusinessHoursConfig(timezone="America/Los_Angeles", weekend_open=True)
        tz = ZoneInfo("America/Los_Angeles")
        saturday = datetime(2026, 3, 7, 10, 0, tzinfo=tz)
        assert config.is_after_hours(saturday) is False

    def test_holiday(self):
        config = BusinessHoursConfig(
            timezone="America/Los_Angeles",
            holidays=["2026-03-03"],
        )
        tz = ZoneInfo("America/Los_Angeles")
        holiday = datetime(2026, 3, 3, 10, 0, tzinfo=tz)
        assert config.is_after_hours(holiday) is True

    def test_boundary_start(self):
        config = BusinessHoursConfig(timezone="America/Los_Angeles")
        tz = ZoneInfo("America/Los_Angeles")
        # Exactly at 09:00 — should be in business hours
        at_nine = datetime(2026, 3, 3, 9, 0, tzinfo=tz)
        assert config.is_after_hours(at_nine) is False

    def test_boundary_end(self):
        config = BusinessHoursConfig(timezone="America/Los_Angeles")
        tz = ZoneInfo("America/Los_Angeles")
        # Exactly at 17:00 — should be after hours
        at_five = datetime(2026, 3, 3, 17, 0, tzinfo=tz)
        assert config.is_after_hours(at_five) is True


# --- Intent classification tests ---


@pytest.mark.asyncio
async def test_intent_resolve(after_hours_uc, fake_llm):
    """Resolve intent routes to RAG query."""
    fake_llm.generate_raw.side_effect = [
        # Intent classification
        LLMResponse(text=json.dumps({"intent": "resolve", "topic": "office hours", "urgency": "low", "reasoning": "simple question"})),
        # Triage
        LLMResponse(text=json.dumps({"route": "resolve", "priority": "normal", "question_for_rag": "What are the office hours?", "capture_fields": [], "escalation_reason": "", "reasoning": "ok"})),
    ]

    # Mock the resolve step (QueryResolutionUseCase)
    with patch("rag.agents.usecases.after_hours.AfterHoursUseCase._resolve") as mock_resolve:
        mock_resolve.return_value = {"answer": "Office hours are 9-5", "steps": 2}
        result = await after_hours_uc.handle_call("What are your office hours?", "+15551111111")

    assert result["intent"] == "resolve"
    assert result["priority"] == "normal"
    assert result["call_id"]


@pytest.mark.asyncio
async def test_intent_capture(after_hours_uc, fake_llm):
    """Capture intent extracts caller information."""
    fake_llm.generate_raw.side_effect = [
        LLMResponse(text=json.dumps({"intent": "capture", "topic": "rental application", "urgency": "normal", "reasoning": "wants to apply"})),
        LLMResponse(text=json.dumps({"route": "capture", "priority": "normal", "question_for_rag": "", "capture_fields": ["name", "phone", "reason"], "escalation_reason": "", "reasoning": "capture info"})),
        LLMResponse(text=json.dumps({"captured": {"name": "John", "phone": "+1555", "reason": "rental"}, "missing": [], "summary": "Wants to apply for rental", "follow_up_prompt": ""})),
    ]

    result = await after_hours_uc.handle_call("I want to apply for rental assistance. My name is John.", "+15552222222")
    assert result["intent"] == "capture"


@pytest.mark.asyncio
async def test_intent_escalate(after_hours_uc, fake_llm):
    """Escalate intent returns escalation info."""
    fake_llm.generate_raw.side_effect = [
        LLMResponse(text=json.dumps({"intent": "escalate", "topic": "emergency pipe burst", "urgency": "urgent", "reasoning": "emergency"})),
        LLMResponse(text=json.dumps({"route": "escalate", "priority": "urgent", "question_for_rag": "", "capture_fields": [], "escalation_reason": "Water damage emergency", "reasoning": "urgent"})),
    ]

    result = await after_hours_uc.handle_call("There's a pipe burst in my apartment!", "+15553333333")
    assert result["intent"] == "escalate"
    assert result["priority"] == "urgent"
    assert result["result"]["escalated"] is True
    assert result["result"]["escalation_phone"] == "+15559999999"


# --- Triage routing tests ---


@pytest.mark.asyncio
async def test_triage_overrides_intent(after_hours_uc, fake_llm):
    """Triage can override initial intent classification."""
    fake_llm.generate_raw.side_effect = [
        LLMResponse(text=json.dumps({"intent": "resolve", "topic": "complaint", "urgency": "high", "reasoning": "seems like question"})),
        # Triage overrides to escalate
        LLMResponse(text=json.dumps({"route": "escalate", "priority": "high", "question_for_rag": "", "capture_fields": [], "escalation_reason": "Angry customer needs human", "reasoning": "override"})),
    ]

    result = await after_hours_uc.handle_call("I'm going to sue you!", "+15554444444")
    assert result["intent"] == "escalate"


# --- Morning report tests ---


@pytest.mark.asyncio
async def test_morning_report_with_calls(after_hours_uc, fake_llm, call_store):
    """Morning report aggregates call data."""
    # Save a test call
    call = CallSummary(
        call_id="test-call-1",
        phone="+1555",
        intent="resolve",
        triage_priority="normal",
        summary="Test call",
        resolution="Answered",
        timestamp="2026-03-03T22:00:00",
    )
    await call_store.save_call(call)

    fake_llm.generate_raw.return_value = LLMResponse(
        text=json.dumps({
            "highlights": ["1 call handled overnight"],
            "action_items": ["Review resolved call"],
            "summary": "Quiet night with 1 resolved call",
        })
    )

    report = await after_hours_uc.generate_morning_report(date="2026-03-03")
    assert report["report_date"] == "2026-03-03"
    assert report["total_calls"] >= 1
    assert len(report["highlights"]) > 0


@pytest.mark.asyncio
async def test_morning_report_empty(after_hours_uc, fake_llm):
    """Morning report handles no calls gracefully."""
    report = await after_hours_uc.generate_morning_report(date="2099-01-01")
    assert report["total_calls"] == 0
    assert report["highlights"] == ["No after-hours calls recorded"]


# --- Status tests ---


@pytest.mark.asyncio
async def test_get_status(after_hours_uc):
    """Status endpoint returns business hours config."""
    status = await after_hours_uc.get_status()
    assert "is_after_hours" in status
    assert status["timezone"] == "America/Los_Angeles"
    assert status["business_hours"]["start"] == "09:00"
    assert status["business_hours"]["end"] == "17:00"
    assert status["escalation_phone"] == "+15559999999"


# --- Call store tests ---


@pytest.mark.asyncio
async def test_call_store_save_and_get(call_store):
    """Save and retrieve calls from call store."""
    call = CallSummary(
        call_id="store-test-1",
        phone="+1555",
        intent="resolve",
        summary="Test",
        timestamp="2026-03-03T20:00:00",
    )
    await call_store.save_call(call)

    calls = await call_store.get_calls(date="2026-03-03")
    matching = [c for c in calls if c.call_id == "store-test-1"]
    assert len(matching) == 1


@pytest.mark.asyncio
async def test_call_store_escalated(call_store):
    """Get escalated calls filter works."""
    await call_store.save_call(CallSummary(
        call_id="esc-1", escalated=True, timestamp="2026-03-03T21:00:00"
    ))
    await call_store.save_call(CallSummary(
        call_id="esc-2", escalated=False, timestamp="2026-03-03T21:30:00"
    ))

    escalated = await call_store.get_escalated_calls(date="2026-03-03")
    esc_ids = {c.call_id for c in escalated}
    assert "esc-1" in esc_ids
    assert "esc-2" not in esc_ids
