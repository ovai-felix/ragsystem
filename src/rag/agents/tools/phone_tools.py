"""Phone tool wrappers — expose phone service as agent-callable tools."""

from __future__ import annotations

import logging
from typing import Any

from rag.agents.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


async def phone_call(phone_number: str, greeting: str = "", voice_id: str = "") -> dict[str, Any]:
    """Initiate an outbound phone call."""
    from rag.server import phone_service

    if not phone_service:
        return {"error": "Phone service not available"}

    result = await phone_service.initiate_call(
        phone_number=phone_number,
        greeting=greeting or "Hello, I'm your RAG assistant.",
        voice_id=voice_id,
    )
    return {
        "call_id": result.get("call_id", ""),
        "conversation_id": result.get("conversation_id", ""),
        "status": result.get("status", ""),
    }


async def phone_status(conversation_id: str) -> dict[str, Any]:
    """Check the status of a phone call."""
    from rag.server import phone_service

    if not phone_service:
        return {"error": "Phone service not available"}

    result = await phone_service.get_conversation(conversation_id)
    return {
        "status": result.get("status", ""),
        "duration_seconds": result.get("duration_seconds", 0),
        "transcript": result.get("transcript", []),
    }


def register_phone_tools(registry: ToolRegistry) -> None:
    """Register phone tools with the registry."""
    registry.register(
        name="phone_call",
        description="Initiate an outbound phone call to a contact",
        parameters={
            "type": "object",
            "properties": {
                "phone_number": {"type": "string", "description": "Phone number in E.164 format"},
                "greeting": {"type": "string", "description": "Opening greeting message"},
                "voice_id": {"type": "string", "description": "Voice ID to use"},
            },
            "required": ["phone_number"],
        },
        handler=phone_call,
        read_only=False,  # Requires confirmation
        use_cases=["outbound_campaign"],
    )

    registry.register(
        name="phone_status",
        description="Check the status and transcript of a phone call",
        parameters={
            "type": "object",
            "properties": {
                "conversation_id": {"type": "string", "description": "Conversation ID from phone_call"},
            },
            "required": ["conversation_id"],
        },
        handler=phone_status,
        read_only=True,
        use_cases=["outbound_campaign"],
    )
