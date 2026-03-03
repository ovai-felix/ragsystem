"""Scheduler tool wrappers — expose scheduler adapter as agent-callable tools."""

from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any

from rag.agents.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

# Module-level scheduler adapter (set during registry creation)
_scheduler_adapter = None


def set_scheduler_adapter(adapter) -> None:
    global _scheduler_adapter
    _scheduler_adapter = adapter


async def schedule_check(
    action: str = "available_slots",
    category: str = "",
    date: str = "",
    appointment_id: str = "",
    limit: int = 10,
) -> dict[str, Any]:
    """Read-only scheduler operations — check available slots or get appointment."""
    if not _scheduler_adapter:
        return {"error": "Scheduler adapter not configured"}

    if action == "available_slots":
        slots = await _scheduler_adapter.get_available_slots(
            category=category, date=date, limit=limit
        )
        return {"slots": [asdict(s) for s in slots], "count": len(slots)}

    if action == "get_appointment" and appointment_id:
        appt = await _scheduler_adapter.get_appointment(appointment_id)
        return {"appointment": asdict(appt) if appt else None}

    if action == "list_appointments":
        appts = await _scheduler_adapter.list_appointments(limit=limit)
        return {"appointments": [asdict(a) for a in appts], "count": len(appts)}

    return {"error": f"Unknown schedule_check action: {action}"}


async def schedule_create(
    slot_id: str = "",
    session_id: str = "",
    contact_name: str = "",
    contact_phone: str = "",
    contact_email: str = "",
    category: str = "",
) -> dict[str, Any]:
    """Create an appointment — requires confirmation gate."""
    if not _scheduler_adapter:
        return {"error": "Scheduler adapter not configured"}

    if not slot_id:
        return {"error": "slot_id is required"}

    from rag.agents.models import Appointment

    appointment = Appointment(
        slot_id=slot_id,
        session_id=session_id,
        contact_name=contact_name,
        contact_phone=contact_phone,
        contact_email=contact_email,
        category=category,
    )
    result = await _scheduler_adapter.create_appointment(appointment)
    return {"appointment_id": result.appointment_id, "success": True}


def register_scheduler_tools(registry: ToolRegistry) -> None:
    """Register scheduler tools with the registry."""
    registry.register(
        name="schedule_check",
        description="Check available appointment slots or get appointment details",
        parameters={
            "type": "object",
            "properties": {
                "action": {
                    "type": "string",
                    "enum": ["available_slots", "get_appointment", "list_appointments"],
                },
                "category": {"type": "string", "description": "Filter by category"},
                "date": {"type": "string", "description": "Filter by date (ISO format)"},
                "appointment_id": {"type": "string", "description": "Appointment ID for lookup"},
                "limit": {"type": "integer", "description": "Max results (default: 10)"},
            },
            "required": ["action"],
        },
        handler=schedule_check,
        read_only=True,
        use_cases=["document_intake"],
    )

    registry.register(
        name="schedule_create",
        description="Book an appointment in an available time slot",
        parameters={
            "type": "object",
            "properties": {
                "slot_id": {"type": "string", "description": "Time slot ID to book"},
                "session_id": {"type": "string", "description": "Intake session ID"},
                "contact_name": {"type": "string", "description": "Contact name"},
                "contact_phone": {"type": "string", "description": "Contact phone"},
                "contact_email": {"type": "string", "description": "Contact email"},
                "category": {"type": "string", "description": "Service category"},
            },
            "required": ["slot_id"],
        },
        handler=schedule_create,
        read_only=False,
        use_cases=["document_intake"],
    )
