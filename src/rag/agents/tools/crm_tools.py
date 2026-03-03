"""CRM tool wrappers — expose CRM adapter as agent-callable tools."""

from __future__ import annotations

import logging
from dataclasses import asdict
from typing import Any

from rag.agents.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)

# Module-level CRM adapter (set during registry creation)
_crm_adapter = None


def set_crm_adapter(adapter) -> None:
    global _crm_adapter
    _crm_adapter = adapter


async def crm_read(
    action: str = "search",
    contact_id: str = "",
    query: str = "",
    limit: int = 10,
) -> dict[str, Any]:
    """Read from CRM — search contacts or get interactions."""
    if not _crm_adapter:
        return {"error": "CRM adapter not configured"}

    if action == "get_contact" and contact_id:
        contact = await _crm_adapter.get_contact(contact_id)
        return {"contact": asdict(contact) if contact else None}

    if action == "search":
        contacts = await _crm_adapter.search_contacts(query or "", limit=limit)
        return {"contacts": [asdict(c) for c in contacts], "count": len(contacts)}

    if action == "get_interactions" and contact_id:
        interactions = await _crm_adapter.get_interactions(contact_id, limit=limit)
        return {"interactions": [asdict(i) for i in interactions], "count": len(interactions)}

    return {"error": f"Unknown CRM read action: {action}"}


async def crm_write(
    action: str = "",
    contact_id: str = "",
    interaction_type: str = "",
    summary: str = "",
    outcome: str = "",
    **kwargs: Any,
) -> dict[str, Any]:
    """Write to CRM — add interaction or update contact."""
    if not _crm_adapter:
        return {"error": "CRM adapter not configured"}

    if action == "add_interaction" and contact_id:
        from rag.agents.models import Interaction

        interaction = Interaction(
            contact_id=contact_id,
            interaction_type=interaction_type,
            summary=summary,
            outcome=outcome,
            metadata=kwargs,
        )
        result = await _crm_adapter.add_interaction(interaction)
        return {"interaction_id": result.interaction_id, "success": True}

    if action == "update_contact" and contact_id:
        contact = await _crm_adapter.get_contact(contact_id)
        if not contact:
            return {"error": f"Contact {contact_id} not found"}
        # Update fields from kwargs
        for key, value in kwargs.items():
            if hasattr(contact, key):
                setattr(contact, key, value)
        await _crm_adapter.update_contact(contact)
        return {"contact_id": contact.contact_id, "success": True}

    return {"error": f"Unknown CRM write action: {action}"}


def register_crm_tools(registry: ToolRegistry) -> None:
    """Register CRM tools with the registry."""
    registry.register(
        name="crm_read",
        description="Read from CRM — search contacts or get interaction history",
        parameters={
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["search", "get_contact", "get_interactions"]},
                "contact_id": {"type": "string", "description": "Contact ID for get/interactions"},
                "query": {"type": "string", "description": "Search query for contacts"},
                "limit": {"type": "integer", "description": "Max results (default: 10)"},
            },
            "required": ["action"],
        },
        handler=crm_read,
        read_only=True,
        use_cases=["outbound_campaign"],
    )

    registry.register(
        name="crm_write",
        description="Write to CRM — add interaction or update contact",
        parameters={
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["add_interaction", "update_contact"]},
                "contact_id": {"type": "string", "description": "Contact ID"},
                "interaction_type": {"type": "string", "description": "Type: call, email, note"},
                "summary": {"type": "string", "description": "Interaction summary"},
                "outcome": {"type": "string", "description": "Outcome of interaction"},
            },
            "required": ["action", "contact_id"],
        },
        handler=crm_write,
        read_only=False,  # Requires confirmation
        use_cases=["outbound_campaign"],
    )
