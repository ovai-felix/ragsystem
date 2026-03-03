"""UC5 — After-Hours Autonomous Voice Agent.

Handles calls outside business hours with Greeting/Intent → Triage → Branch:
- resolve: Reuse QueryResolutionUseCase for RAG-based answers
- capture: Extract caller info via CAPTURE_PROMPT
- escalate: Return escalation details for human follow-up
- generate_morning_report: Summarize overnight call activity
"""

from __future__ import annotations

import json
import logging
import time
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime
from typing import Any, AsyncGenerator

from rag.agents.adapters.call_store import CallStoreAdapter
from rag.agents.llm import AgentLLM
from rag.agents.models import BusinessHoursConfig, CallSummary, MorningReport
from rag.agents.prompts import (
    CAPTURE_PROMPT,
    GREETING_INTENT_PROMPT,
    REPORTING_PROMPT,
    TRIAGE_PROMPT,
)
from rag.agents.verticals import build_prompt_context, get_vertical

logger = logging.getLogger(__name__)


class AfterHoursUseCase:
    """UC5: After-Hours Autonomous Voice Agent."""

    def __init__(
        self,
        call_store: CallStoreAdapter,
        llm: AgentLLM | None = None,
        timezone: str = "America/Los_Angeles",
        escalation_phone: str = "",
    ) -> None:
        self.call_store = call_store
        self.llm = llm or AgentLLM()
        self.hours_config = BusinessHoursConfig(timezone=timezone)
        self.escalation_phone = escalation_phone
        self._call_steps: dict[str, list[dict]] = defaultdict(list)

    def _emit_step(
        self, call_id: str, node: str, summary: str, latency_ms: float
    ) -> dict:
        """Record and return a step event."""
        step = {
            "node": node,
            "step": len(self._call_steps[call_id]) + 1,
            "summary": summary,
            "latency_ms": round(latency_ms, 1),
            "use_case": "after_hours",
        }
        self._call_steps[call_id].append(step)
        return step

    def is_after_hours(self, now: datetime | None = None) -> bool:
        """Check if current time is outside business hours."""
        return self.hours_config.is_after_hours(now)

    async def handle_call(
        self, transcript: str, phone: str = "", vertical: str = ""
    ) -> dict[str, Any]:
        """Process an after-hours call through the full pipeline."""
        # Pre-create call for step tracking
        call = CallSummary(phone=phone, intent="", triage_priority="normal")
        call_id = call.call_id

        # Step 1: Greeting / Intent classification
        t0 = time.perf_counter()
        intent_data = await self._classify_intent(transcript, vertical=vertical)
        latency = (time.perf_counter() - t0) * 1000
        intent = intent_data.get("intent", "capture")
        topic = intent_data.get("topic", "")
        urgency = intent_data.get("urgency", "normal")
        self._emit_step(call_id, "greeting_intent", f"Intent: {intent}, urgency: {urgency}", latency)

        # Step 2: Triage
        t0 = time.perf_counter()
        triage_data = await self._triage(intent, topic, urgency, transcript, vertical=vertical)
        latency = (time.perf_counter() - t0) * 1000
        route = triage_data.get("route", intent)

        # Check vertical-specific escalation keywords
        if vertical:
            v_config = get_vertical(vertical)
            transcript_lower = transcript.lower()
            if any(kw in transcript_lower for kw in v_config.uc5_escalation_keywords):
                route = "escalate"
                triage_data["escalation_reason"] = v_config.uc5_escalation_reason
        priority = triage_data.get("priority", "normal")
        self._emit_step(call_id, "triage", f"Route: {route}, priority: {priority}", latency)

        call.intent = route
        call.triage_priority = priority

        # Step 3: Branch by route
        if route == "resolve":
            t0 = time.perf_counter()
            result = await self._resolve(
                triage_data.get("question_for_rag", transcript), vertical=vertical
            )
            latency = (time.perf_counter() - t0) * 1000
            call.summary = topic
            call.resolution = result.get("answer", "")
            call.crm_logged = True
            self._emit_step(call_id, "resolve", f"RAG answer ({len(call.resolution)} chars)", latency)

        elif route == "capture":
            t0 = time.perf_counter()
            capture_fields = triage_data.get("capture_fields", ["name", "phone", "reason"])
            if vertical:
                v_config = get_vertical(vertical)
                capture_fields = v_config.uc5_capture_fields
            result = await self._capture(
                transcript,
                capture_fields,
                vertical=vertical,
            )
            latency = (time.perf_counter() - t0) * 1000
            call.summary = result.get("summary", topic)
            call.resolution = json.dumps(result.get("captured", {}))
            call.crm_logged = True
            self._emit_step(call_id, "capture", f"Captured caller info", latency)

        elif route == "escalate":
            result = {
                "escalated": True,
                "reason": triage_data.get("escalation_reason", "Urgent matter"),
                "priority": priority,
                "escalation_phone": self.escalation_phone,
            }
            call.summary = topic
            call.escalated = True
            call.crm_logged = True
            self._emit_step(call_id, "escalate", f"Escalated: {priority}", 0)

        else:
            result = {"error": f"Unknown route: {route}"}

        # Save call record
        await self.call_store.save_call(call)

        return {
            "call_id": call.call_id,
            "intent": route,
            "priority": priority,
            "topic": topic,
            "result": result,
            "timestamp": call.timestamp,
            "steps": list(self._call_steps.get(call_id, [])),
        }

    async def generate_morning_report(
        self, date: str = "", vertical: str = ""
    ) -> dict[str, Any]:
        """Generate a morning report for the given date's calls."""
        if not date:
            date = datetime.utcnow().strftime("%Y-%m-%d")

        report_id = f"report-{date}"

        calls = await self.call_store.get_calls(date=date)

        if not calls:
            report = MorningReport(
                report_date=date,
                total_calls=0,
                highlights=["No after-hours calls recorded"],
                action_items=[],
                calls=[],
            )
            result = asdict(report)
            result["steps"] = []
            return result

        # Build call summaries text
        call_texts = []
        for c in calls:
            call_texts.append(
                f"- [{c.triage_priority}] {c.intent}: {c.summary}"
                + (f" (ESCALATED)" if c.escalated else "")
            )

        prompt = REPORTING_PROMPT.format(
            vertical_context=build_prompt_context(vertical),
            date=date,
            total_calls=len(calls),
            call_summaries="\n".join(call_texts),
        )
        t0 = time.perf_counter()
        resp = await self.llm.generate_raw(prompt)
        latency = (time.perf_counter() - t0) * 1000

        try:
            data = json.loads(resp.text)
        except json.JSONDecodeError:
            data = {
                "highlights": [f"{len(calls)} calls received"],
                "action_items": ["Review call logs manually"],
                "summary": f"{len(calls)} after-hours calls recorded on {date}",
            }

        self._emit_step(
            report_id, "reporting",
            f"Generated report for {len(calls)} calls", latency,
        )

        report = MorningReport(
            report_date=date,
            total_calls=len(calls),
            resolved_count=sum(1 for c in calls if c.intent == "resolve"),
            captured_count=sum(1 for c in calls if c.intent == "capture"),
            escalated_count=sum(1 for c in calls if c.escalated),
            highlights=data.get("highlights", []),
            action_items=data.get("action_items", []),
            calls=calls,
        )
        result = asdict(report)
        result["steps"] = list(self._call_steps.get(report_id, []))
        return result

    async def handle_call_stream(
        self, transcript: str, phone: str = "", vertical: str = ""
    ) -> AsyncGenerator[dict, None]:
        """Process call with SSE step events."""
        call = CallSummary(phone=phone, intent="", triage_priority="normal")
        call_id = call.call_id

        # Intent
        t0 = time.perf_counter()
        intent_data = await self._classify_intent(transcript, vertical=vertical)
        latency = (time.perf_counter() - t0) * 1000
        intent = intent_data.get("intent", "capture")
        topic = intent_data.get("topic", "")
        urgency = intent_data.get("urgency", "normal")
        step = self._emit_step(call_id, "greeting_intent", f"Intent: {intent}, urgency: {urgency}", latency)
        yield {"type": "step", "data": step}

        # Triage
        t0 = time.perf_counter()
        triage_data = await self._triage(intent, topic, urgency, transcript, vertical=vertical)
        latency = (time.perf_counter() - t0) * 1000
        route = triage_data.get("route", intent)
        priority = triage_data.get("priority", "normal")

        # Check vertical-specific escalation keywords
        if vertical:
            v_config = get_vertical(vertical)
            transcript_lower = transcript.lower()
            if any(kw in transcript_lower for kw in v_config.uc5_escalation_keywords):
                route = "escalate"
                triage_data["escalation_reason"] = v_config.uc5_escalation_reason

        step = self._emit_step(call_id, "triage", f"Route: {route}, priority: {priority}", latency)
        yield {"type": "step", "data": step}

        call.intent = route
        call.triage_priority = priority

        if route == "resolve":
            t0 = time.perf_counter()
            result = await self._resolve(triage_data.get("question_for_rag", transcript), vertical=vertical)
            latency = (time.perf_counter() - t0) * 1000
            call.summary = topic
            call.resolution = result.get("answer", "")
            call.crm_logged = True
            step = self._emit_step(call_id, "resolve", f"RAG answer ({len(call.resolution)} chars)", latency)
            yield {"type": "step", "data": step}

        elif route == "capture":
            t0 = time.perf_counter()
            capture_fields = triage_data.get("capture_fields", ["name", "phone", "reason"])
            if vertical:
                v_cfg = get_vertical(vertical)
                capture_fields = v_cfg.uc5_capture_fields
            result = await self._capture(transcript, capture_fields, vertical=vertical)
            latency = (time.perf_counter() - t0) * 1000
            call.summary = result.get("summary", topic)
            call.resolution = json.dumps(result.get("captured", {}))
            call.crm_logged = True
            step = self._emit_step(call_id, "capture", f"Captured caller info", latency)
            yield {"type": "step", "data": step}

        elif route == "escalate":
            result = {
                "escalated": True,
                "reason": triage_data.get("escalation_reason", "Urgent matter"),
                "priority": priority,
                "escalation_phone": self.escalation_phone,
            }
            call.summary = topic
            call.escalated = True
            call.crm_logged = True
            step = self._emit_step(call_id, "escalate", f"Escalated: {priority}", 0)
            yield {"type": "step", "data": step}
        else:
            result = {"error": f"Unknown route: {route}"}

        await self.call_store.save_call(call)

        yield {
            "type": "done",
            "data": {
                "call_id": call.call_id,
                "intent": route,
                "priority": priority,
                "topic": topic,
                "result": result,
                "timestamp": call.timestamp,
                "steps": list(self._call_steps.get(call_id, [])),
            },
        }

    async def get_status(self) -> dict[str, Any]:
        """Return after-hours status information."""
        return {
            "is_after_hours": self.is_after_hours(),
            "timezone": self.hours_config.timezone,
            "business_hours": {
                "start": self.hours_config.weekday_start,
                "end": self.hours_config.weekday_end,
                "weekend_open": self.hours_config.weekend_open,
            },
            "escalation_phone": self.escalation_phone,
        }

    async def _classify_intent(self, transcript: str, vertical: str = "") -> dict[str, Any]:
        """Classify caller intent from transcript."""
        prompt = GREETING_INTENT_PROMPT.format(
            vertical_context=build_prompt_context(vertical),
            transcript=transcript,
        )
        resp = await self.llm.generate_raw(prompt)

        try:
            return json.loads(resp.text)
        except json.JSONDecodeError:
            return {"intent": "capture", "topic": transcript[:100], "urgency": "normal"}

    async def _triage(
        self, intent: str, topic: str, urgency: str, transcript: str, vertical: str = ""
    ) -> dict[str, Any]:
        """Triage the call to determine routing."""
        prompt = TRIAGE_PROMPT.format(
            vertical_context=build_prompt_context(vertical),
            intent=intent, topic=topic, urgency=urgency, transcript=transcript,
        )
        resp = await self.llm.generate_raw(prompt)

        try:
            return json.loads(resp.text)
        except json.JSONDecodeError:
            return {
                "route": intent,
                "priority": urgency if urgency != "low" else "normal",
                "question_for_rag": topic,
                "capture_fields": ["name", "phone", "reason"],
                "escalation_reason": "",
            }

    async def _resolve(self, question: str, vertical: str = "") -> dict[str, Any]:
        """Resolve a query using QueryResolutionUseCase."""
        try:
            from rag.agents.usecases.query_resolution import QueryResolutionUseCase

            uc = QueryResolutionUseCase()
            state = await uc.run(question, vertical=vertical)
            return {
                "answer": state.final_answer or "I could not find a specific answer.",
                "steps": state.step_count,
            }
        except Exception as e:
            logger.error("Resolve failed: %s", e)
            return {"answer": f"I was unable to look that up: {e}", "steps": 0}

    async def _capture(
        self, transcript: str, capture_fields: list[str], vertical: str = ""
    ) -> dict[str, Any]:
        """Capture caller information from transcript."""
        prompt = CAPTURE_PROMPT.format(
            vertical_context=build_prompt_context(vertical),
            transcript=transcript,
            capture_fields=", ".join(capture_fields),
        )
        resp = await self.llm.generate_raw(prompt)

        try:
            return json.loads(resp.text)
        except json.JSONDecodeError:
            return {
                "captured": {},
                "missing": capture_fields,
                "summary": transcript[:200],
                "follow_up_prompt": "Could you please provide your name and callback number?",
            }
