"""Tests for scheduler adapter — slot CRUD, appointment booking, template retrieval."""

import os
import pytest
import tempfile

from rag.agents.adapters.sqlite_scheduler import SQLiteSchedulerAdapter
from rag.agents.models import Appointment


@pytest.fixture
def db_path():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield path
    os.unlink(path)


@pytest.fixture
def adapter(db_path):
    return SQLiteSchedulerAdapter(db_path=db_path)


@pytest.mark.asyncio
async def test_get_available_slots(adapter):
    slots = await adapter.get_available_slots()
    assert len(slots) > 0
    assert len(slots) <= 10  # default limit
    assert all(s.available for s in slots)


@pytest.mark.asyncio
async def test_get_available_slots_with_limit(adapter):
    slots = await adapter.get_available_slots(limit=5)
    assert len(slots) <= 5


@pytest.mark.asyncio
async def test_create_appointment(adapter):
    slots = await adapter.get_available_slots(limit=1)
    assert len(slots) > 0
    slot = slots[0]

    appt = Appointment(
        slot_id=slot.slot_id,
        session_id="test-session",
        contact_name="Jane Doe",
        contact_phone="+15559999999",
        contact_email="jane@test.com",
        category="housing",
    )
    result = await adapter.create_appointment(appt)
    assert result.appointment_id == appt.appointment_id
    assert result.contact_name == "Jane Doe"

    # Slot should now be unavailable
    remaining = await adapter.get_available_slots()
    booked_ids = {s.slot_id for s in remaining}
    assert slot.slot_id not in booked_ids


@pytest.mark.asyncio
async def test_get_appointment(adapter):
    slots = await adapter.get_available_slots(limit=1)
    appt = Appointment(slot_id=slots[0].slot_id, session_id="s1", contact_name="Bob")
    await adapter.create_appointment(appt)

    fetched = await adapter.get_appointment(appt.appointment_id)
    assert fetched is not None
    assert fetched.contact_name == "Bob"


@pytest.mark.asyncio
async def test_get_appointment_not_found(adapter):
    await adapter._ensure_init()
    result = await adapter.get_appointment("nonexistent")
    assert result is None


@pytest.mark.asyncio
async def test_cancel_appointment(adapter):
    slots = await adapter.get_available_slots(limit=1)
    slot = slots[0]

    appt = Appointment(slot_id=slot.slot_id, session_id="s1")
    await adapter.create_appointment(appt)

    success = await adapter.cancel_appointment(appt.appointment_id)
    assert success is True

    # Slot should be available again
    available = await adapter.get_available_slots()
    available_ids = {s.slot_id for s in available}
    assert slot.slot_id in available_ids


@pytest.mark.asyncio
async def test_cancel_nonexistent_appointment(adapter):
    await adapter._ensure_init()
    result = await adapter.cancel_appointment("nonexistent")
    assert result is False


@pytest.mark.asyncio
async def test_list_appointments(adapter):
    slots = await adapter.get_available_slots(limit=2)
    for slot in slots:
        appt = Appointment(slot_id=slot.slot_id, session_id="s1")
        await adapter.create_appointment(appt)

    appts = await adapter.list_appointments()
    assert len(appts) == 2


@pytest.mark.asyncio
async def test_list_appointments_by_session(adapter):
    slots = await adapter.get_available_slots(limit=2)
    await adapter.create_appointment(Appointment(slot_id=slots[0].slot_id, session_id="s1"))
    await adapter.create_appointment(Appointment(slot_id=slots[1].slot_id, session_id="s2"))

    appts = await adapter.list_appointments(session_id="s1")
    assert len(appts) == 1
    assert appts[0].session_id == "s1"


@pytest.mark.asyncio
async def test_get_template_by_category_housing(adapter):
    tmpl = await adapter.get_template_by_category("housing")
    assert tmpl is not None
    assert tmpl.category == "housing"
    assert len(tmpl.fields) >= 4


@pytest.mark.asyncio
async def test_get_template_by_category_benefits(adapter):
    tmpl = await adapter.get_template_by_category("benefits")
    assert tmpl is not None
    assert tmpl.category == "benefits"
    assert len(tmpl.fields) >= 4


@pytest.mark.asyncio
async def test_get_template_by_category_general(adapter):
    tmpl = await adapter.get_template_by_category("general")
    assert tmpl is not None
    assert tmpl.category == "general"


@pytest.mark.asyncio
async def test_get_template_not_found(adapter):
    tmpl = await adapter.get_template_by_category("nonexistent")
    assert tmpl is None


@pytest.mark.asyncio
async def test_demo_data_seeded(adapter):
    """Demo data includes 20 slots and 3 templates."""
    slots = await adapter.get_available_slots(limit=50)
    assert len(slots) == 20

    for cat in ["housing", "benefits", "general"]:
        tmpl = await adapter.get_template_by_category(cat)
        assert tmpl is not None
