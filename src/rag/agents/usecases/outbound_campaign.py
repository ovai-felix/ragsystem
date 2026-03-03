"""UC3 — Outbound Campaign Agent.

Research Agent → Script Planner → Confirm → Call → Post-Call Agent
for each contact in a campaign.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict
from typing import Any

from rag.agents.llm import AgentLLM
from rag.agents.models import AgentState, AgentStatus, CallResult
from rag.agents.prompts import POST_CALL_PROMPT, RESEARCH_AGENT_PROMPT, SCRIPT_PLANNER_PROMPT
from rag.agents.verticals import build_prompt_context

logger = logging.getLogger(__name__)


class OutboundCampaignUseCase:
    """UC3: Per-contact pipeline — Research → Script → Confirm → Call → Post-Call."""

    def __init__(self, llm: AgentLLM | None = None) -> None:
        self.llm = llm or AgentLLM()

    async def research_contact(
        self,
        contact_id: str,
        campaign_context: str = "",
        collection_name: str = "",
        vertical: str = "",
    ) -> dict[str, Any]:
        """Research a contact using CRM and RAG data."""
        from rag.agents.tools.crm_tools import crm_read
        from rag.agents.tools.rag_tools import rag_retrieve

        # Get contact info
        contact_data = await crm_read(action="get_contact", contact_id=contact_id)
        contact = contact_data.get("contact")
        if not contact:
            return {"error": f"Contact {contact_id} not found"}

        # Get interaction history
        interactions = await crm_read(action="get_interactions", contact_id=contact_id, limit=5)

        # Research from RAG
        company = contact.get("company", "")
        rag_data = await rag_retrieve(
            query=f"{company} {contact.get('role', '')} needs",
            top_k=3,
        )

        prompt = RESEARCH_AGENT_PROMPT.format(
            vertical_context=build_prompt_context(vertical),
            contact_info=json.dumps(contact, indent=2),
            campaign_context=campaign_context,
            collection_name=collection_name or "default",
        )

        response = await self.llm.generate_raw(prompt)

        try:
            cleaned = response.text.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            research = json.loads(cleaned)
        except (json.JSONDecodeError, ValueError):
            research = {
                "company_summary": company,
                "relevant_products": [],
                "talking_points": [],
                "recent_interactions": str(interactions.get("interactions", [])),
                "recommended_approach": response.text[:300],
            }

        return {
            "contact": contact,
            "interactions": interactions.get("interactions", []),
            "rag_context": rag_data.get("chunks", []),
            "research": research,
        }

    async def plan_script(
        self,
        contact: dict[str, Any],
        research_findings: dict[str, Any],
        campaign_objective: str = "",
        script_template: str = "",
        vertical: str = "",
    ) -> dict[str, Any]:
        """Create a personalized call script."""
        prompt = SCRIPT_PLANNER_PROMPT.format(
            vertical_context=build_prompt_context(vertical),
            contact_name=contact.get("name", "Unknown"),
            contact_role=contact.get("role", ""),
            contact_company=contact.get("company", ""),
            research_findings=json.dumps(research_findings, indent=2),
            campaign_objective=campaign_objective,
            script_template=script_template or "(no template)",
        )

        response = await self.llm.generate_raw(prompt)

        try:
            cleaned = response.text.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            return json.loads(cleaned)
        except (json.JSONDecodeError, ValueError):
            return {
                "greeting": f"Hello {contact.get('name', '')}",
                "opening": response.text[:300],
                "key_points": [],
                "objection_handling": {},
                "closing": "",
                "notes": "",
            }

    async def post_call_analysis(
        self,
        transcript: list[dict],
        contact_name: str = "",
        campaign_objective: str = "",
        vertical: str = "",
    ) -> dict[str, Any]:
        """Analyze a completed call and prepare CRM updates."""
        prompt = POST_CALL_PROMPT.format(
            vertical_context=build_prompt_context(vertical),
            transcript=json.dumps(transcript, indent=2) if transcript else "(no transcript)",
            contact_name=contact_name,
            campaign_objective=campaign_objective,
        )

        response = await self.llm.generate_raw(prompt)

        try:
            cleaned = response.text.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            return json.loads(cleaned)
        except (json.JSONDecodeError, ValueError):
            return {
                "outcome": "neutral",
                "summary": response.text[:300],
                "key_takeaways": [],
                "next_action": "",
                "crm_update": {},
                "sentiment": "neutral",
            }

    async def process_contact(
        self,
        contact_id: str,
        campaign_objective: str = "",
        script_template: str = "",
        collection_name: str = "",
        auto_call: bool = False,
        vertical: str = "",
    ) -> CallResult:
        """Full pipeline for a single contact.

        If auto_call is False, stops after script planning (confirmation needed).
        """
        # 1. Research
        research_data = await self.research_contact(
            contact_id=contact_id,
            campaign_context=campaign_objective,
            collection_name=collection_name,
            vertical=vertical,
        )

        if "error" in research_data:
            return CallResult(contact_id=contact_id, status="failed", summary=research_data["error"])

        contact = research_data["contact"]

        # 2. Script planning
        script = await self.plan_script(
            contact=contact,
            research_findings=research_data.get("research", {}),
            campaign_objective=campaign_objective,
            script_template=script_template,
            vertical=vertical,
        )

        if not auto_call:
            return CallResult(
                contact_id=contact_id,
                status="pending_approval",
                summary=json.dumps({"script": script, "research": research_data.get("research", {})}),
            )

        # 3. Make call (if auto_call)
        from rag.agents.tools.phone_tools import phone_call, phone_status

        greeting = script.get("greeting", f"Hello {contact.get('name', '')}")
        call_result = await phone_call(
            phone_number=contact.get("phone", ""),
            greeting=greeting,
        )

        if call_result.get("error"):
            return CallResult(
                contact_id=contact_id,
                status="failed",
                summary=call_result["error"],
            )

        # 4. Post-call analysis
        conv_id = call_result.get("conversation_id", "")
        if conv_id:
            status_data = await phone_status(conv_id)
            transcript = status_data.get("transcript", [])
            analysis = await self.post_call_analysis(
                transcript=transcript,
                contact_name=contact.get("name", ""),
                campaign_objective=campaign_objective,
                vertical=vertical,
            )

            # 5. CRM update
            crm_update = analysis.get("crm_update", {})
            if crm_update:
                from rag.agents.tools.crm_tools import crm_write

                await crm_write(
                    action="add_interaction",
                    contact_id=contact_id,
                    interaction_type="call",
                    summary=crm_update.get("summary", analysis.get("summary", "")),
                    outcome=crm_update.get("outcome", analysis.get("outcome", "")),
                )

            return CallResult(
                contact_id=contact_id,
                call_id=call_result.get("call_id", ""),
                status=analysis.get("outcome", "completed"),
                duration_seconds=status_data.get("duration_seconds", 0),
                summary=analysis.get("summary", ""),
                next_action=analysis.get("next_action", ""),
                crm_updated=True,
            )

        return CallResult(
            contact_id=contact_id,
            call_id=call_result.get("call_id", ""),
            status="completed",
        )
