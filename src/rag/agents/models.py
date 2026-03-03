"""Agent data models — state machine, tools, campaigns, CRM."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


# --- Agent state machine ---


class AgentStatus(str, Enum):
    IDLE = "idle"
    PLANNING = "planning"
    EXECUTING = "executing"
    REFLECTING = "reflecting"
    CLARIFYING = "clarifying"
    SYNTHESIZING = "synthesizing"
    DONE = "done"
    ERROR = "error"


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    parameters: dict[str, Any]  # JSON Schema
    handler: Any = None  # async callable, set at registration
    read_only: bool = True  # non-read-only requires confirmation gate
    use_cases: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ToolResult:
    tool_name: str
    success: bool
    data: Any = None
    error: str | None = None
    latency_ms: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0


class PlannerAction(str, Enum):
    TOOL_CALL = "tool_call"
    CLARIFY = "clarify"
    SYNTHESIZE = "synthesize"


@dataclass(frozen=True)
class PlannerDecision:
    action: PlannerAction
    tool_name: str | None = None
    tool_args: dict[str, Any] = field(default_factory=dict)
    clarify_question: str | None = None
    reasoning: str = ""


@dataclass
class AgentState:
    agent_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    session_id: str = ""
    use_case: str = ""
    vertical: str = ""
    status: AgentStatus = AgentStatus.IDLE
    query: str = ""
    steps: list[dict[str, Any]] = field(default_factory=list)
    working_memory: list[str] = field(default_factory=list)
    structured_data: dict[str, Any] = field(default_factory=dict)
    history: list[dict[str, str]] = field(default_factory=list)
    final_answer: str = ""
    error: str | None = None
    current_plan: PlannerDecision | None = None
    pending_confirmation: dict[str, Any] | None = None
    tokens_total: int = 0
    cost_usd: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    @property
    def step_count(self) -> int:
        return len(self.steps)

    def add_step(self, node: str, **data: Any) -> None:
        self.steps.append({"node": node, "step": self.step_count + 1, **data})

    def add_working_memory(self, entry: str) -> None:
        self.working_memory.append(entry)

    def set_status(self, status: AgentStatus) -> None:
        self.status = status


# --- Campaign models ---


class CampaignStatus(str, Enum):
    DRAFT = "draft"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


@dataclass
class CampaignSchedule:
    start_time: str = ""  # ISO 8601
    end_time: str = ""
    timezone: str = "UTC"
    max_concurrent_calls: int = 1
    retry_count: int = 2
    retry_delay_minutes: int = 30


@dataclass
class CallResult:
    contact_id: str = ""
    call_id: str = ""
    status: str = ""  # "completed", "no_answer", "voicemail", "failed"
    duration_seconds: float = 0.0
    summary: str = ""
    next_action: str = ""
    crm_updated: bool = False
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())


@dataclass
class Campaign:
    campaign_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    name: str = ""
    description: str = ""
    status: CampaignStatus = CampaignStatus.DRAFT
    schedule: CampaignSchedule = field(default_factory=CampaignSchedule)
    contact_ids: list[str] = field(default_factory=list)
    script_template: str = ""
    collection_name: str = ""
    results: list[CallResult] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())

    @property
    def completed_count(self) -> int:
        return len(self.results)

    @property
    def total_count(self) -> int:
        return len(self.contact_ids)


# --- CRM models ---


@dataclass
class Contact:
    contact_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    name: str = ""
    email: str = ""
    phone: str = ""
    company: str = ""
    role: str = ""
    tags: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())


@dataclass
class Interaction:
    interaction_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    contact_id: str = ""
    interaction_type: str = ""  # "call", "email", "note"
    summary: str = ""
    outcome: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())


# --- UC4: Document Intake & Qualification ---


@dataclass
class QualificationField:
    field_id: str = ""
    label: str = ""  # e.g. "Monthly income"
    field_type: str = "text"  # "text", "number", "choice", "date"
    required: bool = True
    options: list[str] = field(default_factory=list)  # for choice fields
    validation: str = ""  # optional regex or rule hint


@dataclass
class QualificationTemplate:
    template_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    category: str = ""  # "housing", "benefits", "general"
    name: str = ""
    description: str = ""
    fields: list[QualificationField] = field(default_factory=list)


class IntakeStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    ELIGIBLE = "eligible"
    INELIGIBLE = "ineligible"
    SCHEDULED = "scheduled"
    COMPLETED = "completed"


@dataclass
class IntakeSession:
    session_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    category: str = ""
    vertical: str = ""
    template_id: str = ""
    status: IntakeStatus = IntakeStatus.IN_PROGRESS
    answers: dict[str, str] = field(default_factory=dict)
    pending_question: str = ""
    pending_field_id: str = ""
    current_field_index: int = 0
    eligibility_result: str = ""
    eligibility_reasoning: str = ""
    appointment_id: str = ""
    contact_info: dict[str, str] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())


@dataclass
class TimeSlot:
    slot_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    date: str = ""  # ISO date
    start_time: str = ""  # HH:MM
    end_time: str = ""  # HH:MM
    available: bool = True
    category: str = ""  # optional: restrict by category


@dataclass
class Appointment:
    appointment_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    slot_id: str = ""
    session_id: str = ""
    contact_name: str = ""
    contact_phone: str = ""
    contact_email: str = ""
    category: str = ""
    status: str = "confirmed"  # "confirmed", "cancelled"
    created_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())


# --- UC5: After-Hours Autonomous Voice Agent ---


@dataclass
class BusinessHoursConfig:
    timezone: str = "America/Los_Angeles"
    weekday_start: str = "09:00"
    weekday_end: str = "17:00"
    weekend_open: bool = False
    holidays: list[str] = field(default_factory=list)  # ISO dates

    def is_after_hours(self, now: datetime | None = None) -> bool:
        """Check if the given time (or current time) is outside business hours."""
        from zoneinfo import ZoneInfo

        tz = ZoneInfo(self.timezone)
        if now is None:
            now = datetime.now(tz)
        elif now.tzinfo is None:
            now = now.replace(tzinfo=tz)
        else:
            now = now.astimezone(tz)

        date_str = now.strftime("%Y-%m-%d")
        if date_str in self.holidays:
            return True

        # Weekend check (0=Mon, 6=Sun)
        if now.weekday() >= 5 and not self.weekend_open:
            return True

        current_time = now.strftime("%H:%M")
        return current_time < self.weekday_start or current_time >= self.weekday_end


@dataclass
class EscalationRule:
    keywords: list[str] = field(default_factory=list)
    priority: str = "normal"  # "normal", "high", "urgent"
    reason: str = ""


@dataclass
class CallSummary:
    call_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    phone: str = ""
    intent: str = ""  # "resolve", "capture", "escalate"
    triage_priority: str = "normal"
    summary: str = ""
    resolution: str = ""
    escalated: bool = False
    crm_logged: bool = False
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())


@dataclass
class MorningReport:
    report_date: str = ""
    total_calls: int = 0
    resolved_count: int = 0
    captured_count: int = 0
    escalated_count: int = 0
    highlights: list[str] = field(default_factory=list)
    action_items: list[str] = field(default_factory=list)
    calls: list[CallSummary] = field(default_factory=list)
    generated_at: str = field(default_factory=lambda: datetime.utcnow().isoformat())
