"""Tests for UC4 — Document Intake & Qualification."""

import os
import json
import pytest
import tempfile
from unittest.mock import AsyncMock, MagicMock

from rag.agents.adapters.sqlite_scheduler import SQLiteSchedulerAdapter
from rag.agents.llm import LLMResponse
from rag.agents.models import IntakeStatus
from rag.agents.usecases.document_intake import DocumentIntakeUseCase


@pytest.fixture
def db_path():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    os.unlink(path)


@pytest.fixture
def scheduler(db_path):
    return SQLiteSchedulerAdapter(db_path=db_path)


@pytest.fixture
def fake_llm():
    llm = MagicMock()
    llm.generate_raw = AsyncMock()
    return llm


@pytest.fixture
def intake_uc(scheduler, fake_llm):
    return DocumentIntakeUseCase(scheduler=scheduler, llm=fake_llm)


@pytest.mark.asyncio
async def test_classifier_listing(intake_uc, fake_llm):
    """Classifier routes listing statement to listing category (autotrader vertical)."""
    fake_llm.generate_raw.return_value = LLMResponse(
        text=json.dumps({"category": "listing", "confidence": 0.9, "reasoning": "vehicle listing"})
    )

    result = await intake_uc.start("I want to list my car for sale", vertical="autotrader")
    assert result["category"] == "listing"
    assert result["status"] == "in_progress"
    assert result["pending_question"]  # Should have first question


@pytest.mark.asyncio
async def test_classifier_vertical_category(intake_uc, fake_llm):
    """Classifier routes to correct vertical-specific category."""
    fake_llm.generate_raw.return_value = LLMResponse(
        text=json.dumps({"category": "symptom_triage", "confidence": 0.85, "reasoning": "symptoms"})
    )

    result = await intake_uc.start("I have a headache and fever", vertical="kaiser")
    assert result["category"] == "symptom_triage"
    assert result["status"] == "in_progress"


@pytest.mark.asyncio
async def test_classifier_fallback_to_general(intake_uc, fake_llm):
    """Invalid category falls back to general."""
    fake_llm.generate_raw.return_value = LLMResponse(
        text=json.dumps({"category": "unknown_category", "confidence": 0.5, "reasoning": "unclear"})
    )

    result = await intake_uc.start("I have a question")
    assert result["category"] == "general"


@pytest.mark.asyncio
async def test_classifier_malformed_json(intake_uc, fake_llm):
    """Malformed JSON from classifier defaults to general."""
    fake_llm.generate_raw.return_value = LLMResponse(text="not json at all")

    result = await intake_uc.start("Something random")
    assert result["category"] == "general"


@pytest.mark.asyncio
async def test_interviewer_accepts_answer(intake_uc, fake_llm):
    """Interviewer accepts a valid answer and advances to next question."""
    # Start session
    fake_llm.generate_raw.return_value = LLMResponse(
        text=json.dumps({"category": "general", "confidence": 0.9, "reasoning": "general"})
    )
    start_result = await intake_uc.start("I have a question")
    session_id = start_result["session_id"]
    assert start_result["progress"]["current"] == 0

    # Answer first question
    fake_llm.generate_raw.return_value = LLMResponse(
        text=json.dumps({"accepted": True, "parsed_value": "John Smith", "follow_up": "", "reasoning": "valid name"})
    )
    answer_result = await intake_uc.answer(session_id, "John Smith")
    assert answer_result["progress"]["current"] == 1
    assert "g1" in answer_result["answers"]


@pytest.mark.asyncio
async def test_interviewer_rejects_answer(intake_uc, fake_llm):
    """Interviewer rejects an invalid answer and re-asks."""
    fake_llm.generate_raw.return_value = LLMResponse(
        text=json.dumps({"category": "general", "confidence": 0.9, "reasoning": "general"})
    )
    start_result = await intake_uc.start("question")
    session_id = start_result["session_id"]

    fake_llm.generate_raw.return_value = LLMResponse(
        text=json.dumps({"accepted": False, "parsed_value": "", "follow_up": "Please provide your full name", "reasoning": "not a name"})
    )
    answer_result = await intake_uc.answer(session_id, "????")
    assert answer_result["progress"]["current"] == 0  # Not advanced
    assert "Please provide your full name" in answer_result["pending_question"]


@pytest.mark.asyncio
async def test_eligibility_eligible(intake_uc, fake_llm):
    """Full flow: start → answer all questions → eligible."""
    # Start with general (4 fields)
    fake_llm.generate_raw.return_value = LLMResponse(
        text=json.dumps({"category": "general", "confidence": 0.9, "reasoning": "general"})
    )
    start = await intake_uc.start("general inquiry")
    sid = start["session_id"]

    # Answer all 4 general fields
    for i in range(4):
        if i < 3:
            fake_llm.generate_raw.return_value = LLMResponse(
                text=json.dumps({"accepted": True, "parsed_value": f"answer_{i}", "follow_up": "", "reasoning": "ok"})
            )
        else:
            # Last answer triggers eligibility check — need 2 LLM calls
            fake_llm.generate_raw.side_effect = [
                LLMResponse(text=json.dumps({"accepted": True, "parsed_value": f"answer_{i}", "follow_up": "", "reasoning": "ok"})),
                LLMResponse(text=json.dumps({"eligible": True, "reasoning": "Meets criteria", "recommendations": ["Apply online"], "next_steps": "Submit documents"})),
            ]

        result = await intake_uc.answer(sid, f"answer {i}")
        fake_llm.generate_raw.side_effect = None

    assert result["status"] == "eligible"
    assert result["eligibility_result"] == "eligible"


@pytest.mark.asyncio
async def test_eligibility_ineligible(intake_uc, fake_llm):
    """Full flow ending with ineligible."""
    fake_llm.generate_raw.return_value = LLMResponse(
        text=json.dumps({"category": "general", "confidence": 0.9, "reasoning": "general"})
    )
    start = await intake_uc.start("inquiry")
    sid = start["session_id"]

    for i in range(4):
        if i < 3:
            fake_llm.generate_raw.return_value = LLMResponse(
                text=json.dumps({"accepted": True, "parsed_value": f"answer_{i}", "follow_up": "", "reasoning": "ok"})
            )
        else:
            fake_llm.generate_raw.side_effect = [
                LLMResponse(text=json.dumps({"accepted": True, "parsed_value": f"answer_{i}", "follow_up": "", "reasoning": "ok"})),
                LLMResponse(text=json.dumps({"eligible": False, "reasoning": "Does not qualify", "recommendations": [], "next_steps": "Contact office"})),
            ]

        result = await intake_uc.answer(sid, f"answer {i}")
        fake_llm.generate_raw.side_effect = None

    assert result["status"] == "ineligible"


@pytest.mark.asyncio
async def test_schedule_appointment(intake_uc, fake_llm, scheduler):
    """Schedule appointment after eligibility."""
    # Fast-track to eligible status
    fake_llm.generate_raw.return_value = LLMResponse(
        text=json.dumps({"category": "general", "confidence": 0.9, "reasoning": "general"})
    )
    start = await intake_uc.start("inquiry")
    sid = start["session_id"]

    for i in range(4):
        if i < 3:
            fake_llm.generate_raw.return_value = LLMResponse(
                text=json.dumps({"accepted": True, "parsed_value": f"a{i}", "follow_up": "", "reasoning": "ok"})
            )
        else:
            fake_llm.generate_raw.side_effect = [
                LLMResponse(text=json.dumps({"accepted": True, "parsed_value": f"a{i}", "follow_up": "", "reasoning": "ok"})),
                LLMResponse(text=json.dumps({"eligible": True, "reasoning": "OK", "recommendations": [], "next_steps": "Schedule"})),
            ]
        await intake_uc.answer(sid, f"a{i}")
        fake_llm.generate_raw.side_effect = None

    # Get a slot and schedule
    slots = await scheduler.get_available_slots(limit=1)
    result = await intake_uc.schedule(
        sid, slot_id=slots[0].slot_id, contact_name="Jane", contact_phone="+1555000"
    )
    assert result["status"] == "scheduled"
    assert result["appointment_id"]


@pytest.mark.asyncio
async def test_get_session(intake_uc, fake_llm):
    """Get session returns current state."""
    fake_llm.generate_raw.return_value = LLMResponse(
        text=json.dumps({"category": "general", "confidence": 0.9, "reasoning": "general"})
    )
    start = await intake_uc.start("inquiry")
    sid = start["session_id"]

    session = intake_uc.get_session(sid)
    assert session is not None
    assert session["session_id"] == sid


@pytest.mark.asyncio
async def test_get_session_not_found(intake_uc):
    """Get session returns None for unknown session."""
    assert intake_uc.get_session("nonexistent") is None


@pytest.mark.asyncio
async def test_answer_wrong_session(intake_uc):
    """Answer on nonexistent session returns error."""
    result = await intake_uc.answer("nonexistent", "hello")
    assert "error" in result
