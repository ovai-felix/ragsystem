"""UC4 — Document Intake & Qualification.

Stateful session-based flow: Classify → Interview (Q&A) → Eligibility → Schedule.
The interviewer is user-driven (one HTTP request per answer), not an AgentEngine loop.
"""

from __future__ import annotations

import json
import logging
import time
from collections import defaultdict
from dataclasses import asdict
from typing import Any, AsyncGenerator

from rag.agents.adapters.scheduler import SchedulerAdapter
from rag.agents.llm import AgentLLM
from rag.agents.models import (
    Appointment,
    IntakeSession,
    IntakeStatus,
    QualificationTemplate,
)
from rag.agents.prompts import CLASSIFIER_PROMPT, ELIGIBILITY_PROMPT, INTERVIEWER_PLANNER_PROMPT
from rag.agents.verticals import build_prompt_context, get_vertical

logger = logging.getLogger(__name__)


class DocumentIntakeUseCase:
    """UC4: Document Intake & Qualification with stateful sessions."""

    def __init__(
        self,
        scheduler: SchedulerAdapter,
        llm: AgentLLM | None = None,
    ) -> None:
        self.scheduler = scheduler
        self.llm = llm or AgentLLM()
        self._sessions: dict[str, IntakeSession] = {}
        self._templates: dict[str, QualificationTemplate] = {}
        self._session_steps: dict[str, list[dict]] = defaultdict(list)

    def _emit_step(
        self, session_id: str, node: str, summary: str, latency_ms: float
    ) -> dict:
        """Record and return a step event."""
        step = {
            "node": node,
            "step": len(self._session_steps[session_id]) + 1,
            "summary": summary,
            "latency_ms": round(latency_ms, 1),
            "use_case": "intake",
        }
        self._session_steps[session_id].append(step)
        return step

    async def start(self, statement: str, vertical: str = "") -> dict[str, Any]:
        """Classify the statement, load template, ask the first question."""
        # Create a temporary session_id for step tracking
        session = IntakeSession(
            category="",
            vertical=vertical,
            template_id="",
            status=IntakeStatus.IN_PROGRESS,
            current_field_index=0,
        )
        self._sessions[session.session_id] = session

        # Step 1: Classify
        category = await self._classify(statement, session_id=session.session_id, vertical=vertical)

        # Step 2: Load template
        template = await self._get_template(category, vertical=vertical)
        if not template:
            return {"error": f"No template found for category: {category}"}

        # Step 3: Update session with real data
        session.category = category
        session.template_id = template.template_id

        # Step 4: Ask first question
        first_field = template.fields[0]
        session.pending_question = self._format_question(first_field)
        session.pending_field_id = first_field.field_id

        self._templates[template.template_id] = template

        logger.info(
            "Intake started (session=%s, category=%s, template=%s)",
            session.session_id, category, template.name,
        )

        return self._session_response(session, template)

    async def answer(self, session_id: str, response: str) -> dict[str, Any]:
        """Process an answer, ask next question or run eligibility."""
        session = self._sessions.get(session_id)
        if not session:
            return {"error": "Session not found"}
        if session.status != IntakeStatus.IN_PROGRESS:
            return {"error": f"Session is {session.status.value}, cannot accept answers"}

        template = self._templates.get(session.template_id)
        if not template:
            return {"error": "Template not found"}

        current_field = template.fields[session.current_field_index]

        # Parse the answer via LLM
        parsed = await self._parse_answer(session, current_field, response, template)

        if not parsed.get("accepted", False):
            # Re-ask the same question
            session.pending_question = parsed.get("follow_up", session.pending_question)
            return self._session_response(session, template)

        # Accept the answer
        session.answers[current_field.field_id] = parsed.get("parsed_value", response)
        session.current_field_index += 1

        # Check if all fields answered
        if session.current_field_index >= len(template.fields):
            # Run eligibility
            return await self._run_eligibility(session, template)

        # Ask next question
        next_field = template.fields[session.current_field_index]
        session.pending_question = self._format_question(next_field)
        session.pending_field_id = next_field.field_id

        return self._session_response(session, template)

    async def schedule(
        self,
        session_id: str,
        slot_id: str,
        contact_name: str = "",
        contact_phone: str = "",
        contact_email: str = "",
    ) -> dict[str, Any]:
        """Book an appointment for the session."""
        session = self._sessions.get(session_id)
        if not session:
            return {"error": "Session not found"}
        if session.status not in (IntakeStatus.ELIGIBLE, IntakeStatus.IN_PROGRESS):
            return {"error": f"Session is {session.status.value}, cannot schedule"}

        appointment = Appointment(
            slot_id=slot_id,
            session_id=session_id,
            contact_name=contact_name,
            contact_phone=contact_phone,
            contact_email=contact_email,
            category=session.category,
        )
        t0 = time.perf_counter()
        result = await self.scheduler.create_appointment(appointment)
        latency = (time.perf_counter() - t0) * 1000

        session.appointment_id = result.appointment_id
        session.status = IntakeStatus.SCHEDULED
        self._emit_step(
            session_id, "scheduler",
            f"Appointment {result.appointment_id} booked", latency,
        )
        session.contact_info = {
            "name": contact_name,
            "phone": contact_phone,
            "email": contact_email,
        }

        template = self._templates.get(session.template_id)
        return self._session_response(session, template)

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        """Get session state."""
        session = self._sessions.get(session_id)
        if not session:
            return None
        template = self._templates.get(session.template_id)
        return self._session_response(session, template)

    async def _classify(self, statement: str, session_id: str = "", vertical: str = "") -> str:
        """Classify a statement into a service category."""
        v_config = get_vertical(vertical)
        available_categories = v_config.uc4_categories
        prompt = CLASSIFIER_PROMPT.format(
            vertical_context=build_prompt_context(vertical),
            statement=statement,
            categories=", ".join(available_categories),
        )
        t0 = time.perf_counter()
        resp = await self.llm.generate_raw(prompt)
        latency = (time.perf_counter() - t0) * 1000

        try:
            data = json.loads(resp.text)
            category = data.get("category", "general")
            if category not in available_categories:
                category = "general"
        except (json.JSONDecodeError, KeyError):
            logger.warning("Classifier returned invalid JSON, defaulting to 'general'")
            category = "general"

        if session_id:
            self._emit_step(session_id, "classifier", f"Classified as '{category}'", latency)
        return category

    async def _parse_answer(
        self,
        session: IntakeSession,
        field,
        response: str,
        template: QualificationTemplate,
    ) -> dict[str, Any]:
        """Parse a caller's answer using the interviewer prompt."""
        options_text = ""
        if field.field_type == "choice" and field.options:
            options_text = f"Valid options: {', '.join(field.options)}"

        previous = "\n".join(
            f"- {fld.label}: {session.answers[fld.field_id]}"
            for fld in template.fields
            if fld.field_id in session.answers
        ) or "(none yet)"

        prompt = INTERVIEWER_PLANNER_PROMPT.format(
            vertical_context=build_prompt_context(session.vertical),
            field_label=field.label,
            field_type=field.field_type,
            options_text=options_text,
            caller_response=response,
            previous_answers=previous,
        )
        t0 = time.perf_counter()
        resp = await self.llm.generate_raw(prompt)
        latency = (time.perf_counter() - t0) * 1000

        try:
            parsed = json.loads(resp.text)
        except json.JSONDecodeError:
            parsed = {"accepted": True, "parsed_value": response, "follow_up": "", "reasoning": "fallback"}

        accepted = parsed.get("accepted", False)
        self._emit_step(
            session.session_id,
            "interviewer",
            f"Field '{field.field_id}' {'accepted' if accepted else 'rejected'}",
            latency,
        )
        return parsed

    async def _run_eligibility(
        self,
        session: IntakeSession,
        template: QualificationTemplate,
    ) -> dict[str, Any]:
        """Run eligibility check on completed answers."""
        answers_text = "\n".join(
            f"- {fld.label}: {session.answers.get(fld.field_id, 'N/A')}"
            for fld in template.fields
        )

        prompt = ELIGIBILITY_PROMPT.format(
            vertical_context=build_prompt_context(session.vertical),
            category=session.category,
            template_name=template.name,
            answers=answers_text,
        )
        t0 = time.perf_counter()
        resp = await self.llm.generate_raw(prompt)
        latency = (time.perf_counter() - t0) * 1000

        try:
            data = json.loads(resp.text)
            eligible = data.get("eligible", False)
            session.status = IntakeStatus.ELIGIBLE if eligible else IntakeStatus.INELIGIBLE
            session.eligibility_result = "eligible" if eligible else "ineligible"
            session.eligibility_reasoning = data.get("reasoning", "")
            session.pending_question = ""
            session.pending_field_id = ""
        except json.JSONDecodeError:
            eligible = True
            session.status = IntakeStatus.ELIGIBLE
            session.eligibility_result = "eligible"
            session.eligibility_reasoning = "Unable to parse eligibility — defaulting to eligible"

        self._emit_step(
            session.session_id,
            "eligibility",
            f"Result: {'eligible' if eligible else 'ineligible'}",
            latency,
        )

        return self._session_response(session, template)

    async def _get_template(self, category: str, vertical: str = "") -> QualificationTemplate | None:
        """Get or cache a qualification template. Check vertical templates first."""
        # Check vertical-specific templates first
        if vertical:
            v_config = get_vertical(vertical)
            for t in v_config.uc4_templates:
                if t.category == category:
                    return t

        # Fallback to cached or scheduler
        if category in self._templates:
            for t in self._templates.values():
                if t.category == category:
                    return t
        return await self.scheduler.get_template_by_category(category)

    def _format_question(self, field) -> str:
        """Format a field into a conversational question."""
        q = field.label
        if field.field_type == "choice" and field.options:
            q += f" (options: {', '.join(field.options)})"
        if not field.required:
            q += " (optional)"
        return q

    def _session_response(
        self,
        session: IntakeSession,
        template: QualificationTemplate | None,
    ) -> dict[str, Any]:
        """Build a response dict from session state."""
        total_fields = len(template.fields) if template else 0
        return {
            "session_id": session.session_id,
            "category": session.category,
            "status": session.status.value,
            "pending_question": session.pending_question,
            "pending_field_id": session.pending_field_id,
            "answers": session.answers,
            "progress": {
                "current": session.current_field_index,
                "total": total_fields,
            },
            "eligibility_result": session.eligibility_result,
            "eligibility_reasoning": session.eligibility_reasoning,
            "appointment_id": session.appointment_id,
            "contact_info": session.contact_info,
            "created_at": session.created_at,
            "steps": list(self._session_steps.get(session.session_id, [])),
        }

    # --- Streaming generators ---

    async def start_stream(self, statement: str, vertical: str = "") -> AsyncGenerator[dict, None]:
        """Classify + first question, yielding step events via SSE."""
        session = IntakeSession(
            category="",
            vertical=vertical,
            template_id="",
            status=IntakeStatus.IN_PROGRESS,
            current_field_index=0,
        )
        self._sessions[session.session_id] = session

        category = await self._classify(statement, session_id=session.session_id, vertical=vertical)
        yield {"type": "step", "data": self._session_steps[session.session_id][-1]}

        template = await self._get_template(category, vertical=vertical)
        if not template:
            yield {"type": "error", "data": {"error": f"No template for {category}"}}
            return

        session.category = category
        session.template_id = template.template_id

        first_field = template.fields[0]
        session.pending_question = self._format_question(first_field)
        session.pending_field_id = first_field.field_id
        self._templates[template.template_id] = template

        yield {"type": "done", "data": self._session_response(session, template)}

    async def answer_stream(
        self, session_id: str, response: str
    ) -> AsyncGenerator[dict, None]:
        """Process answer, yielding step events via SSE."""
        session = self._sessions.get(session_id)
        if not session:
            yield {"type": "error", "data": {"error": "Session not found"}}
            return
        if session.status != IntakeStatus.IN_PROGRESS:
            yield {"type": "error", "data": {"error": f"Session is {session.status.value}"}}
            return

        template = self._templates.get(session.template_id)
        if not template:
            yield {"type": "error", "data": {"error": "Template not found"}}
            return

        current_field = template.fields[session.current_field_index]
        parsed = await self._parse_answer(session, current_field, response, template)
        yield {"type": "step", "data": self._session_steps[session_id][-1]}

        if not parsed.get("accepted", False):
            session.pending_question = parsed.get("follow_up", session.pending_question)
            yield {"type": "done", "data": self._session_response(session, template)}
            return

        session.answers[current_field.field_id] = parsed.get("parsed_value", response)
        session.current_field_index += 1

        if session.current_field_index >= len(template.fields):
            result = await self._run_eligibility(session, template)
            yield {"type": "step", "data": self._session_steps[session_id][-1]}
            yield {"type": "done", "data": result}
            return

        next_field = template.fields[session.current_field_index]
        session.pending_question = self._format_question(next_field)
        session.pending_field_id = next_field.field_id
        yield {"type": "done", "data": self._session_response(session, template)}
