# Agentic Voice AI — Implementation Spec

> **Status:** Draft v1
> **Date:** 2026-03-02
> **Extends:** `project1-rag-system.md`, `voice-ai-spec.md`
> **Reference:** `agenticworkflow` project (orchestration patterns), `agentic_voice_matrix.xlsx` (market context)

---

## 1. Executive Summary

Add agentic orchestration to the existing RAG + Voice AI system, enabling multi-step reasoning, parallel retrieval across document collections, outbound phone campaigns with RAG context, voice-driven intake qualification, and autonomous after-hours call handling.

**5 Use Cases:**
1. Multi-Step Voice Query Resolution (3 agents)
2. Transfer Chain Orchestration (5 agents)
3. Outbound Campaign Agent with RAG Context (4 agents)
4. Document Intake & Qualification (4 agents)
5. After-Hours Autonomous Voice Agent (5 agents)

**21 total agent roles** across all use cases, **12-14 distinct implementations** after reuse.

**Two-release rollout:**
- **Release 1:** Core agent framework + Use Cases 1, 2, 3
- **Release 2:** Use Cases 4, 5

---

## 2. Design Decisions (Locked)

| # | Decision | Choice | Rationale |
|---|----------|--------|-----------|
| 1 | Agent orchestration framework | **Custom state machine** | No LangGraph dependency. Lightweight, full control. Port patterns (Plan→Act→Reflect) without the framework. |
| 2 | Session/memory persistence | **Redis** | Cross-turn agent memory, working memory accumulation, structured data persistence. New Docker service. |
| 3 | LLM backends | **OpenAI + Anthropic (existing)** | Already configured and tested. No Ollama/Llama 3. |
| 4 | Observability | **Structured JSON logging** | Extend existing `python-json-logger`. Log agent_id, step_number, node_name, latency, tokens. No span-based tracing system. |
| 5 | CRM integration | **Pluggable interface + SQLite mock** | Abstract CRM adapter interface. SQLite mock for demo. Real adapters (HubSpot, Salesforce) added later. |
| 6 | Frontend | **Extend existing Next.js app** | New pages/tabs for agent dashboard, campaign manager, call logs. Shared auth. |
| 7 | Agent step budget | **Hard 5-step cap** | Matches agenticworkflow. Auto-synthesize at cap. Configurable per use case. |
| 8 | Demo vertical | **Vertical-agnostic** | Keep existing document corpus. Agents work with any content. |
| 9 | Confirmation gates | **WebSocket push** | Real-time approval prompts via existing WebSocket infrastructure. |

---

## 3. Architecture Overview

### 3.1 System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        NEXT.JS FRONTEND                                 │
│  ┌──────────┐  ┌──────────────┐  ┌──────────────┐  ┌───────────────┐  │
│  │ Chat +   │  │ Agent        │  │ Campaign     │  │ Call Logs &   │  │
│  │ Voice UI │  │ Dashboard    │  │ Manager      │  │ Reports       │  │
│  └────┬─────┘  └──────┬───────┘  └──────┬───────┘  └───────┬───────┘  │
│       │               │                 │                   │          │
│       └───────────────┴────────┬────────┴───────────────────┘          │
│                                │ REST + SSE + WebSocket                │
└────────────────────────────────┼───────────────────────────────────────┘
                                 │
┌────────────────────────────────┼───────────────────────────────────────┐
│                         FASTAPI BACKEND                                │
│                                │                                       │
│  ┌─────────────────────────────▼──────────────────────────────────┐    │
│  │                    AGENT ORCHESTRATOR                           │    │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────┐  │    │
│  │  │ State    │  │ Agent    │  │ Tool     │  │ Confirmation │  │    │
│  │  │ Machine  │  │ Registry │  │ Registry │  │ Gate (WS)    │  │    │
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────────┘  │    │
│  └────────────────────────────────────────────────────────────────┘    │
│                                │                                       │
│  ┌─────────┬──────────┬────────┼────────┬──────────┬──────────────┐   │
│  │         │          │        │        │          │              │   │
│  ▼         ▼          ▼        ▼        ▼          ▼              ▼   │
│ Retriever Generator  Voice   Phone   CRM       Session        Auth   │
│ (hybrid)  (LLM)     Manager  Service  Adapter   Manager              │
│                                                                       │
└───────────────┬──────────┬──────────┬──────────┬─────────────────────┘
                │          │          │          │
         ┌──────▼───┐ ┌───▼────┐ ┌───▼────┐ ┌──▼──────┐
         │ ChromaDB │ │ Redis  │ │Eleven- │ │ SQLite  │
         │          │ │        │ │ Labs   │ │(Users,  │
         │          │ │        │ │        │ │ CRM,    │
         │          │ │        │ │        │ │ Usage)  │
         └──────────┘ └────────┘ └────────┘ └─────────┘
```

### 3.2 Agent State Machine (Custom)

Ported from agenticworkflow's LangGraph pattern, implemented as a pure Python state machine.

```
                    ┌──────────────┐
                    │    START     │
                    └──────┬───────┘
                           │
                    ┌──────▼───────┐
              ┌────►│   PLANNER    │◄────────────────┐
              │     └──────┬───────┘                  │
              │            │                          │
              │     ┌──────▼───────┐          ┌──────┴───────┐
              │     │   EXECUTOR   │          │  REFLECTOR   │
              │     └──────┬───────┘          └──────▲───────┘
              │            │                         │
              │            │    ┌─────────────┐      │
              │            └───►│ TOOL RESULT │──────┘
              │                 └─────────────┘
              │
              │     ┌──────────────┐
              ├─────│   CLARIFY    │──► (pause, wait for user input)
              │     └──────────────┘
              │
              │     ┌──────────────┐
              └─────│ SYNTHESIZER  │──► END
                    └──────────────┘

Budget enforcement: step_count >= 5 → force SYNTHESIZER
Token budget: total_tokens > 50,000 → force SYNTHESIZER
Cycle detection: same plan twice → force SYNTHESIZER
```

### 3.3 Agent State Schema

```python
@dataclass
class AgentState:
    # Identity
    agent_id: str                          # UUID for this agent run
    use_case: str                          # "query_resolution" | "transfer_chain" | etc.

    # Conversation
    messages: list[Message]                # Full conversation history
    session_id: str                        # Links to session manager

    # Working memory (accumulated across steps)
    working_memory: str                    # LLM-generated summary of findings so far
    structured_data: dict[str, Any]        # Key-value facts extracted by reflector

    # Execution state
    status: str                            # "planning" | "executing" | "reflecting" | "clarifying" | "synthesizing" | "done" | "error"
    current_plan: str                      # Planner's latest reasoning
    step_count: int                        # Current step (0-indexed)
    max_steps: int                         # Hard cap (default: 5)

    # Budget tracking
    total_tokens: int
    total_cost: float

    # Safety
    tool_failure_count: int
    confirmation_pending: dict | None      # For write operation gates
    _previous_plan: str | None             # Cycle detection
    _tool_cache: dict                      # Deduplication cache

    # Output
    final_answer: str | None
```

---

## 4. Core Agent Framework (Shared Infrastructure)

Everything in this section is built once and shared across all 5 use cases.

### 4.1 State Machine Engine

**File:** `src/rag/agents/engine.py`

```python
class AgentEngine:
    """Custom state machine that drives Plan→Act→Reflect loops."""

    async def run(self, state: AgentState) -> AgentState:
        """Main loop: plan → execute → reflect → repeat until done."""

    async def step(self, state: AgentState) -> AgentState:
        """Execute one step of the agent loop."""

    def should_force_synthesis(self, state: AgentState) -> bool:
        """Check budget, step count, cycle detection."""
```

**Key behaviors:**
- Async-native (fits into existing FastAPI event loop)
- Emits structured log events at each node transition
- Supports pause/resume for confirmation gates and clarify nodes
- Serializable state for Redis persistence

### 4.2 Agent Nodes

**Directory:** `src/rag/agents/nodes/`

| Node | File | Responsibility |
|------|------|----------------|
| **Planner** | `planner.py` | Analyzes state, decides next action: `tool_call`, `clarify`, or `synthesize` |
| **Executor** | `executor.py` | Looks up tool from registry, validates input, runs tool, handles confirmation gates |
| **Reflector** | `reflector.py` | Reviews tool output, updates working memory + structured data, decides if more steps needed |
| **Clarify** | `clarify.py` | Pauses execution, returns clarifying question to user |
| **Synthesizer** | `synthesizer.py` | Produces final answer from working memory + structured data + conversation history |

### 4.3 Tool Registry

**File:** `src/rag/agents/tools/registry.py`

Wraps existing ragsystem components as agent-callable tools:

| Tool Name | Wraps | Read-Only | Description |
|-----------|-------|-----------|-------------|
| `rag_retrieve` | `retriever.py` | Yes | Hybrid search with optional metadata filters |
| `rag_query` | `generator.py` | Yes | RAG retrieval + LLM generation (single-shot) |
| `voice_stt` | `voice/manager.py` | Yes | Speech-to-text transcription |
| `voice_tts` | `voice/manager.py` | Yes | Text-to-speech synthesis |
| `phone_call` | `voice/phone.py` | **No** | Initiate outbound phone call (requires confirmation) |
| `phone_status` | `voice/phone.py` | Yes | Poll call status and transcript |
| `crm_read` | CRM adapter | Yes | Read customer/contact records |
| `crm_write` | CRM adapter | **No** | Update CRM records (requires confirmation) |
| `schedule_create` | Scheduler adapter | **No** | Create appointment/callback (requires confirmation) |
| `collection_query` | `retriever.py` | Yes | Query a specific document collection by metadata filter |

**Tool interface:**
```python
@dataclass
class ToolDefinition:
    name: str
    description: str
    parameters: dict              # JSON Schema
    read_only: bool
    timeout_seconds: int = 30
    execute: Callable[[dict], Awaitable[ToolResult]]

@dataclass(frozen=True)
class ToolResult:
    success: bool
    data: Any
    error: str | None
    latency_ms: float
```

### 4.4 Confirmation Gate

**File:** `src/rag/agents/confirmation.py`

For non-read-only tools (phone calls, CRM writes, scheduling):

1. Executor detects `tool.read_only == False`
2. Agent state set to `confirmation_pending` with action details
3. State serialized to Redis
4. WebSocket push sent to frontend: `{"event": "confirmation_required", "data": {...}}`
5. Agent loop pauses (coroutine awaits Redis pubsub)
6. User approves/rejects via frontend → WebSocket → Redis pubsub
7. Agent loop resumes with decision
8. Timeout: 5 minutes → auto-reject, force synthesis

### 4.5 Redis Integration

**File:** `src/rag/agents/memory.py`

| Key Pattern | Data | TTL |
|-------------|------|-----|
| `agent:{agent_id}:state` | Serialized AgentState | 24h |
| `session:{session_id}:agents` | List of agent_ids for this session | 24h |
| `session:{session_id}:working_memory` | Accumulated cross-turn memory | 24h |
| `session:{session_id}:structured_data` | Accumulated facts | 24h |
| `confirmation:{agent_id}` | Pending confirmation payload | 5min |
| `campaign:{campaign_id}:state` | Campaign execution state | 7d |

**Pub/Sub channels:**
- `confirmation:{agent_id}` — approval/rejection signals
- `agent:{agent_id}:events` — real-time step updates for frontend

### 4.6 CRM Adapter Interface

**File:** `src/rag/agents/adapters/crm.py`

```python
class CRMAdapter(ABC):
    """Abstract CRM interface. Implementations: SQLiteMock, HubSpot, Salesforce."""

    async def get_contact(self, contact_id: str) -> Contact | None: ...
    async def search_contacts(self, query: str, limit: int = 10) -> list[Contact]: ...
    async def update_contact(self, contact_id: str, fields: dict) -> bool: ...
    async def create_contact(self, fields: dict) -> Contact: ...
    async def log_interaction(self, contact_id: str, interaction: Interaction) -> bool: ...
    async def get_interactions(self, contact_id: str, limit: int = 20) -> list[Interaction]: ...

@dataclass
class Contact:
    id: str
    name: str
    phone: str | None
    email: str | None
    company: str | None
    metadata: dict[str, Any]

@dataclass
class Interaction:
    id: str
    contact_id: str
    type: str                     # "call" | "email" | "note" | "meeting"
    summary: str
    timestamp: datetime
    agent_id: str | None          # Which agent handled this
    outcome: str | None
    metadata: dict[str, Any]
```

**SQLite mock:** `src/rag/agents/adapters/sqlite_crm.py`
- Tables: `contacts`, `interactions`
- Pre-seeded with demo data (10-20 sample contacts)

### 4.7 Structured Logging

Extend existing `logging_config.py` with agent-specific fields:

```json
{
  "timestamp": "2026-03-02T14:30:00Z",
  "level": "INFO",
  "logger": "agent",
  "agent_id": "abc123",
  "use_case": "query_resolution",
  "session_id": "sess_456",
  "node": "planner",
  "step": 2,
  "action": "tool_call",
  "tool": "rag_retrieve",
  "latency_ms": 342,
  "tokens_in": 1200,
  "tokens_out": 85,
  "cost_usd": 0.0042
}
```

---

## 5. Use Case 1: Multi-Step Voice Query Resolution

### 5.1 Overview

| Property | Value |
|----------|-------|
| Agent count | 3 (Planner, Retrieval Executor, Synthesizer/Reflector) |
| Pattern | Sequential loop: Plan → Execute → Reflect → Repeat |
| Max steps | 5 |
| Voice I/O | Yes (STT input, TTS output) |
| New components | None — uses existing retriever + generator + voice |
| Market signal | Failure Demand — 30-50% repeat calls in healthcare/insurance |

### 5.2 Agent Flow

```
User speaks question
    │
    ▼
┌──────────┐
│   STT    │ (ElevenLabs Scribe)
└────┬─────┘
     │ transcribed text
     ▼
┌──────────────┐
│   PLANNER    │ Analyzes query complexity, decides retrieval strategy
│              │ Output: {action: "tool_call", tool: "rag_retrieve", args: {query, filters}}
└──────┬───────┘
       │
       ▼
┌──────────────┐
│  EXECUTOR    │ Runs rag_retrieve with planned query + filters
│              │ Returns: top-5 chunks with scores
└──────┬───────┘
       │
       ▼
┌──────────────┐
│  REFLECTOR   │ Evaluates retrieval quality:
│              │ - Are top scores > 0.3 confidence threshold?
│              │ - Does context answer the question?
│              │ - Should we try a different query angle?
│              │ Updates working_memory with findings
└──────┬───────┘
       │
       ├─── confidence sufficient ──► SYNTHESIZER ──► TTS ──► Audio response
       │
       └─── confidence insufficient ──► PLANNER (rewrite query, try again)
                                        (up to 5 steps total)
```

### 5.3 Planner Prompt (Use Case 1)

```
You are a retrieval planning agent. Given a user question and your working memory
of previous retrieval attempts, decide the next action.

You have these tools:
- rag_retrieve(query, filters): Search documents. Returns ranked chunks with scores.

Rules:
- If this is the first step, use the original question as the query.
- If previous retrieval had low confidence, rewrite the query from a different angle.
- If you have sufficient context in working_memory, output {action: "synthesize"}.
- If the question is ambiguous, output {action: "clarify", question: "..."}.
- Maximum 5 steps. If step >= 4 and you have any context, synthesize with what you have.

Output JSON: {action, tool?, args?, question?}
```

### 5.4 Reflector Logic (Use Case 1)

```
Given the latest retrieval results and your accumulated working_memory:

1. Score the relevance of retrieved chunks to the original question (0-1).
2. Extract key facts into structured_data.
3. Update working_memory with a summary of what you've found so far.
4. Decide: "need_more" or "sufficient".

If the top chunk score is below 0.3, the context is likely insufficient.
If you've found contradictory information, flag it in working_memory.
```

### 5.5 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `POST /agent/query` | POST | Agentic RAG query (text in, text + sources out) |
| `POST /agent/query/stream` | POST | SSE streaming version with step-by-step events |
| `POST /agent/voice/query` | POST | Voice in (audio file), voice out (MP3) with agentic retrieval |
| `WS /ws/agent` | WebSocket | Real-time bidirectional agent interaction |

### 5.6 SSE Event Stream Format

```
event: step
data: {"step": 1, "node": "planner", "action": "tool_call", "tool": "rag_retrieve"}

event: step
data: {"step": 1, "node": "executor", "status": "running", "tool": "rag_retrieve"}

event: step
data: {"step": 1, "node": "reflector", "decision": "need_more", "confidence": 0.25}

event: step
data: {"step": 2, "node": "planner", "action": "tool_call", "tool": "rag_retrieve", "rewritten_query": "..."}

event: step
data: {"step": 2, "node": "reflector", "decision": "sufficient", "confidence": 0.72}

event: token
data: {"content": "Based on "}

event: token
data: {"content": "the documentation, "}

event: sources
data: {"sources": [{"document": "manual.pdf", "page": 12, "score": 0.72}]}

event: done
data: {"agent_id": "abc123", "steps": 2, "total_tokens": 3400, "latency_ms": 2100}
```

---

## 6. Use Case 2: Transfer Chain Orchestration

### 6.1 Overview

| Property | Value |
|----------|-------|
| Agent count | 5 (Router, 3x Collection Retriever, Merger/Synthesizer) |
| Pattern | Fan-out parallel retrieval + sequential merge |
| Max steps | 5 (across all sub-retrievals) |
| Voice I/O | Yes |
| New components | Collection-aware routing, parallel executor |
| Market signal | Transfer Chain Depth — Insurance/Healthcare 3+ transfers |

### 6.2 Agent Flow

```
User question (text or voice)
    │
    ▼
┌──────────────────┐
│   ROUTER AGENT   │ Classifies query intent, identifies relevant collections
│                  │ Input: query + list of available collections (from ChromaDB metadata)
│                  │ Output: {collections: ["billing", "clinical", "scheduling"], sub_queries: [...]}
└──────┬───────────┘
       │
       ├──────────────────┬──────────────────┐
       ▼                  ▼                  ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│ RETRIEVER A  │  │ RETRIEVER B  │  │ RETRIEVER C  │
│ (billing)    │  │ (clinical)   │  │ (scheduling) │
│ filter:      │  │ filter:      │  │ filter:      │
│ doc_type=    │  │ doc_type=    │  │ doc_type=    │
│ "billing"    │  │ "clinical"   │  │ "scheduling" │
└──────┬───────┘  └──────┬───────┘  └──────┬───────┘
       │                 │                  │
       │    (parallel execution via asyncio.gather)
       │                 │                  │
       └────────┬────────┴──────────────────┘
                │
                ▼
┌──────────────────────┐
│   MERGER/SYNTHESIZER │ Fuses results from all retrievers
│                      │ - Deduplicates overlapping chunks
│                      │ - Resolves contradictions
│                      │ - Produces unified answer with per-department citations
└──────────────────────┘
```

### 6.3 Router Agent Prompt

```
You are a query router for a multi-department knowledge base.

Available document collections (from metadata):
{collection_list}

Given the user's question, determine:
1. Which collections are relevant (1-3 collections max).
2. A tailored sub-query for each collection.

Example:
  Question: "What's my billing status and when is my next appointment?"
  Output: {
    "collections": ["billing", "scheduling"],
    "sub_queries": {
      "billing": "billing status account balance payment history",
      "scheduling": "next appointment upcoming schedule"
    }
  }

If only one collection is relevant, return just that one.
Output JSON only.
```

### 6.4 Collection Discovery

Collections are derived from ChromaDB metadata. On startup and after ingestion:

```python
async def discover_collections(vectorstore) -> list[CollectionInfo]:
    """Query ChromaDB metadata to find distinct doc_type values."""
    # Returns: [{"name": "billing", "doc_count": 45}, {"name": "clinical", "doc_count": 120}, ...]
```

This is injected into the Router Agent's prompt dynamically.

### 6.5 Parallel Executor

```python
async def parallel_retrieve(sub_queries: dict[str, str], retriever: Retriever) -> dict[str, list[RetrievedChunk]]:
    """Run multiple filtered retrievals concurrently."""
    tasks = {
        collection: retriever.retrieve(query=sub_query, where={"doc_type": collection})
        for collection, sub_query in sub_queries.items()
    }
    results = await asyncio.gather(*tasks.values(), return_exceptions=True)
    return dict(zip(tasks.keys(), results))
```

---

## 7. Use Case 3: Outbound Campaign Agent with RAG Context

### 7.1 Overview

| Property | Value |
|----------|-------|
| Agent count | 4 (Research, Script Planner, Phone, Post-Call) |
| Pattern | Sequential chain with live phone agent |
| Max steps | 5 per phase (research: 5, call: N/A, post-call: 3) |
| Voice I/O | Phone call (ElevenLabs Conversational AI) |
| New components | Campaign manager, CRM adapter, call scheduler |
| Market signal | Outbound/Inbound Ratio — Collections, Healthcare, Automotive |

### 7.2 Campaign Data Model

```python
@dataclass
class Campaign:
    id: str
    name: str
    description: str
    status: str                           # "draft" | "active" | "paused" | "completed"
    contact_list: list[str]               # Contact IDs from CRM
    script_template: str                  # Base script for the Planner to personalize
    rag_context_query: str                # What to retrieve from knowledge base per contact
    schedule: CampaignSchedule            # When to make calls
    results: list[CallResult]             # Outcomes per contact
    created_at: datetime
    created_by: str                       # User ID

@dataclass
class CampaignSchedule:
    start_time: time                      # Earliest call time (e.g., 09:00)
    end_time: time                        # Latest call time (e.g., 17:00)
    timezone: str
    max_concurrent_calls: int             # Default: 1
    retry_on_no_answer: bool
    max_retries: int                      # Default: 2

@dataclass
class CallResult:
    contact_id: str
    conversation_id: str                  # ElevenLabs conversation ID
    status: str                           # "completed" | "no_answer" | "voicemail" | "rejected" | "error"
    duration_seconds: float
    transcript: str | None
    outcome: str | None                   # Agent-extracted outcome
    next_action: str | None               # Follow-up needed?
    timestamp: datetime
```

### 7.3 Agent Flow

```
Campaign triggered (manual or scheduled)
    │
    ▼
┌─────────────────────┐
│   RESEARCH AGENT    │ For each contact in campaign:
│                     │ 1. Pull contact from CRM (crm_read)
│                     │ 2. Pull recent interactions (crm_read)
│                     │ 3. RAG retrieve relevant context (rag_retrieve)
│                     │ Output: {contact, history, rag_context}
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│ SCRIPT PLANNER      │ Personalizes call script:
│                     │ 1. Takes campaign template + research output
│                     │ 2. Generates personalized talking points
│                     │ 3. Sets negotiation boundaries (if applicable)
│                     │ Output: {personalized_script, objectives, boundaries}
└──────────┬──────────┘
           │
           ▼
┌─────────────────────┐
│ CONFIRMATION GATE   │ ◄── WebSocket push to frontend
│                     │     User sees: contact name, script preview, call objective
│                     │     User approves or rejects
└──────────┬──────────┘
           │ (approved)
           ▼
┌─────────────────────┐
│   PHONE AGENT       │ ElevenLabs Conversational AI:
│                     │ 1. Initiates outbound call
│                     │ 2. Uses personalized script as system prompt
│                     │ 3. RAG webhook available for mid-call queries
│                     │ 4. Follows boundaries set by Script Planner
└──────────┬──────────┘
           │ (call ended)
           ▼
┌─────────────────────┐
│  POST-CALL AGENT    │ 1. Retrieves transcript + call status
│                     │ 2. Extracts structured outcome (LLM)
│                     │ 3. Logs interaction to CRM (crm_write, requires confirmation)
│                     │ 4. Determines next action (retry, escalate, close)
│                     │ 5. Updates campaign results
└─────────────────────┘
```

### 7.4 Campaign Manager

**File:** `src/rag/agents/campaign.py`

```python
class CampaignManager:
    """Orchestrates campaign execution across multiple contacts."""

    async def create_campaign(self, config: CampaignConfig) -> Campaign: ...
    async def start_campaign(self, campaign_id: str) -> None: ...
    async def pause_campaign(self, campaign_id: str) -> None: ...
    async def resume_campaign(self, campaign_id: str) -> None: ...
    async def get_status(self, campaign_id: str) -> CampaignStatus: ...

    async def _process_contact(self, campaign: Campaign, contact_id: str) -> CallResult:
        """Run Research → Script → Confirm → Call → Post-Call for one contact."""
```

### 7.5 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `POST /agent/campaigns` | POST | Create new campaign |
| `GET /agent/campaigns` | GET | List campaigns |
| `GET /agent/campaigns/{id}` | GET | Campaign details + results |
| `POST /agent/campaigns/{id}/start` | POST | Start/resume campaign |
| `POST /agent/campaigns/{id}/pause` | POST | Pause campaign |
| `GET /agent/campaigns/{id}/calls` | GET | Call results for campaign |
| `POST /agent/confirm/{agent_id}` | POST | Approve/reject pending action |

---

## 8. Use Case 4: Document Intake & Qualification (Release 2)

### 8.1 Overview

| Property | Value |
|----------|-------|
| Agent count | 4 (Classifier, Interviewer, Eligibility, Scheduler) |
| Pattern | Sequential chain with multi-turn voice interview |
| Max steps | 5 per agent (Interviewer may use all 5 for Q&A cycles) |
| Voice I/O | Full bidirectional voice conversation |
| New components | Qualification rules engine, scheduling adapter |
| Market signal | Legal intake (5-8 min), Insurance FNOL (12-18 min) |

### 8.2 Agent Flow

```
Caller connects (phone or WebSocket voice)
    │
    ▼
┌──────────────────────┐
│  CLASSIFIER AGENT    │ Listens to caller's initial description
│                      │ 1. STT → transcribe
│                      │ 2. RAG retrieve against practice area / case type docs
│                      │ 3. Classify: {case_type, department, urgency}
│                      │ 4. Load qualification criteria for this case type
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│ INTERVIEWER AGENT    │ Multi-turn voice Q&A loop:
│                      │ 1. Ask qualifying question (TTS)
│                      │ 2. Listen for answer (STT)
│                      │ 3. Validate answer against criteria docs (RAG)
│                      │ 4. Extract structured data
│                      │ 5. Repeat until all required fields collected
│                      │ (Uses CLARIFY node pattern for each Q&A turn)
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│ ELIGIBILITY AGENT    │ Evaluates collected data:
│                      │ 1. Check all required fields present
│                      │ 2. Apply qualification rules from RAG docs
│                      │ 3. Score eligibility (qualified / not qualified / needs review)
│                      │ 4. Generate reasoning for decision
└──────────┬───────────┘
           │
           ├── qualified ──────────────────┐
           │                               ▼
           │                  ┌──────────────────────┐
           │                  │  SCHEDULER AGENT     │
           │                  │  1. Check availability│
           │                  │  2. Book consultation │
           │                  │  3. Send confirmation │
           │                  │  4. Log to CRM       │
           │                  └──────────────────────┘
           │
           └── not qualified / needs review
                               │
                               ▼
                  ┌──────────────────────┐
                  │  Capture details     │
                  │  Log to CRM          │
                  │  Notify staff        │
                  └──────────────────────┘
```

### 8.3 Qualification Rules Model

```python
@dataclass
class QualificationTemplate:
    id: str
    case_type: str                        # "personal_injury" | "insurance_claim" | etc.
    required_fields: list[QualificationField]
    eligibility_rules: list[str]          # Natural language rules evaluated by LLM
    disqualifiers: list[str]              # Immediate rejection criteria

@dataclass
class QualificationField:
    name: str                             # "incident_date" | "injury_type" | etc.
    question: str                         # The question to ask the caller
    validation: str                       # "date" | "text" | "yes_no" | "selection"
    required: bool
    options: list[str] | None             # For selection type
```

Templates are stored as documents in the RAG knowledge base. The Classifier Agent retrieves the correct template based on case type.

### 8.4 Scheduling Adapter Interface

```python
class SchedulerAdapter(ABC):
    """Abstract scheduling interface."""

    async def get_availability(self, date_range: tuple[date, date], provider_id: str | None = None) -> list[TimeSlot]: ...
    async def book_appointment(self, slot: TimeSlot, contact: Contact, notes: str) -> Appointment: ...
    async def cancel_appointment(self, appointment_id: str) -> bool: ...

@dataclass
class TimeSlot:
    start: datetime
    end: datetime
    provider_id: str | None
    provider_name: str | None

@dataclass
class Appointment:
    id: str
    slot: TimeSlot
    contact_id: str
    notes: str
    confirmation_sent: bool
```

**SQLite mock implementation** for demo. Real adapters: Google Calendar, Calendly, etc.

---

## 9. Use Case 5: After-Hours Autonomous Voice Agent (Release 2)

### 9.1 Overview

| Property | Value |
|----------|-------|
| Agent count | 5 (Greeting/Intent, Triage, Resolution, Capture, Reporting) |
| Pattern | Conditional branching + async reporting |
| Max steps | 5 per call |
| Voice I/O | Full bidirectional phone/voice |
| New components | Business hours config, escalation rules, morning report |
| Market signal | After-Hours Volume — 20-35% of calls. "Easiest sell: no staff displaced." |

### 9.2 Agent Flow

```
Incoming call (after hours detected)
    │
    ▼
┌────────────────────────┐
│  GREETING/INTENT AGENT │ 1. Answer with after-hours greeting (TTS)
│                        │ 2. Ask: "How can I help you?" (TTS)
│                        │ 3. Listen for response (STT)
│                        │ 4. Classify intent: {intent, urgency, keywords}
└──────────┬─────────────┘
           │
           ▼
┌────────────────────────┐
│     TRIAGE AGENT       │ Evaluates intent against:
│                        │ 1. RAG knowledge base (can this be answered from docs?)
│                        │ 2. Escalation rules (is this urgent/emergency?)
│                        │ 3. Business rules (does this need a human?)
│                        │ Decision: "resolve" | "capture" | "escalate"
└──────────┬─────────────┘
           │
           ├── resolve ──────────────────────────────────┐
           │                                             ▼
           │                              ┌──────────────────────────┐
           │                              │    RESOLUTION AGENT      │
           │                              │  (Reuses Use Case 1's    │
           │                              │   Plan→Retrieve→Reflect  │
           │                              │   loop via voice)        │
           │                              └──────────────────────────┘
           │
           ├── capture ──────────────────────────────────┐
           │                                             ▼
           │                              ┌──────────────────────────┐
           │                              │     CAPTURE AGENT        │
           │                              │  1. Collect caller info  │
           │                              │  2. Record issue details │
           │                              │  3. Ask preferred time   │
           │                              │  4. Create callback task │
           │                              │  5. Log to CRM          │
           │                              └──────────────────────────┘
           │
           └── escalate ─────► Immediately transfer to on-call number
                               (or emergency protocol)

After all calls processed:
    │
    ▼
┌──────────────────────────┐
│    REPORTING AGENT       │ Runs on schedule (e.g., 7:00 AM):
│                          │ 1. Query Redis for all overnight agent sessions
│                          │ 2. Aggregate: calls handled, resolutions, captures, escalations
│                          │ 3. Generate morning summary (LLM)
│                          │ 4. Identify patterns / recurring issues
│                          │ 5. Deliver report (email, dashboard, or TTS briefing)
└──────────────────────────┘
```

### 9.3 Business Hours Configuration

```python
@dataclass
class BusinessHoursConfig:
    timezone: str                         # "America/New_York"
    regular_hours: dict[str, tuple[time, time]]  # {"monday": (time(9,0), time(17,0)), ...}
    holidays: list[date]                  # Closed dates
    after_hours_greeting: str             # TTS greeting message
    escalation_phone: str | None          # On-call number for urgent
    escalation_keywords: list[str]        # ["emergency", "urgent", "bleeding", ...]

    def is_after_hours(self, now: datetime | None = None) -> bool: ...
```

### 9.4 Escalation Rules

```python
@dataclass
class EscalationRule:
    name: str
    condition: str                        # Natural language condition for LLM evaluation
    action: str                           # "transfer" | "notify" | "log_urgent"
    target: str                           # Phone number, email, or webhook
    priority: int                         # Higher = more urgent

# Example rules:
RULES = [
    EscalationRule("medical_emergency", "Caller describes a medical emergency or life-threatening situation", "transfer", "+1-555-0911", 10),
    EscalationRule("legal_deadline", "Caller mentions a statute of limitations or filing deadline within 48 hours", "notify", "on_call@firm.com", 8),
    EscalationRule("high_value_client", "Caller is identified as a VIP or high-value account in CRM", "transfer", "+1-555-0100", 5),
]
```

### 9.5 Morning Report Model

```python
@dataclass
class MorningReport:
    date: date
    period: tuple[datetime, datetime]     # After-hours window covered
    total_calls: int
    resolved: int
    captured: int
    escalated: int
    avg_duration_seconds: float
    avg_steps_per_call: float
    total_cost_usd: float
    top_topics: list[str]                 # Most common query topics
    unresolved_issues: list[str]          # Items needing human follow-up
    recurring_patterns: list[str]         # LLM-identified trends
    call_details: list[CallSummary]       # Per-call breakdown
```

---

## 10. File Structure

```
src/rag/
├── agents/                              # NEW — Agent orchestration layer
│   ├── __init__.py
│   ├── engine.py                        # Core state machine engine
│   ├── state.py                         # AgentState dataclass + reducers
│   ├── safety.py                        # Budget enforcement, cycle detection
│   ├── confirmation.py                  # WebSocket-based confirmation gates
│   ├── memory.py                        # Redis integration for agent state
│   │
│   ├── nodes/                           # Shared agent nodes
│   │   ├── __init__.py
│   │   ├── planner.py
│   │   ├── executor.py
│   │   ├── reflector.py
│   │   ├── clarify.py
│   │   └── synthesizer.py
│   │
│   ├── tools/                           # Tool wrappers around existing components
│   │   ├── __init__.py
│   │   ├── registry.py                  # Tool registry (lookup, validate, execute)
│   │   ├── rag_tools.py                 # rag_retrieve, rag_query, collection_query
│   │   ├── voice_tools.py              # voice_stt, voice_tts
│   │   ├── phone_tools.py             # phone_call, phone_status
│   │   ├── crm_tools.py               # crm_read, crm_write
│   │   └── schedule_tools.py          # schedule_create, schedule_check
│   │
│   ├── adapters/                        # External system adapters
│   │   ├── __init__.py
│   │   ├── crm.py                       # Abstract CRM interface
│   │   ├── sqlite_crm.py               # SQLite mock CRM
│   │   ├── scheduler.py                # Abstract scheduler interface
│   │   └── sqlite_scheduler.py         # SQLite mock scheduler
│   │
│   ├── usecases/                        # Use case-specific orchestration
│   │   ├── __init__.py
│   │   ├── query_resolution.py          # UC1: Multi-step voice query
│   │   ├── transfer_chain.py            # UC2: Multi-collection routing
│   │   ├── outbound_campaign.py         # UC3: Campaign orchestration
│   │   ├── intake_qualification.py      # UC4: Document intake (Release 2)
│   │   └── after_hours.py              # UC5: After-hours agent (Release 2)
│   │
│   ├── campaign.py                      # Campaign manager
│   ├── prompts.py                       # All agent prompts (centralized)
│   └── models.py                        # Shared data models
│
├── routers/
│   ├── agent.py                         # NEW — Agent API endpoints
│   ├── campaign.py                      # NEW — Campaign management endpoints
│   └── ... (existing routers)
│
└── ... (existing files unchanged)

frontend/src/
├── app/
│   ├── chat/page.tsx                    # Existing — add agent mode toggle
│   ├── agents/page.tsx                  # NEW — Agent dashboard
│   ├── campaigns/page.tsx               # NEW — Campaign manager
│   └── calls/page.tsx                   # NEW — Call logs & reports
│
├── components/
│   ├── agent-step-viewer.tsx            # NEW — Real-time agent step visualization
│   ├── confirmation-modal.tsx           # NEW — Approval prompt for write ops
│   ├── campaign-builder.tsx             # NEW — Campaign creation form
│   ├── campaign-status.tsx              # NEW — Live campaign progress
│   ├── call-log-table.tsx              # NEW — Tabular call results
│   ├── morning-report.tsx              # NEW — Morning report viewer
│   └── ... (existing components)
│
└── lib/
    ├── agent-api.ts                     # NEW — Agent API client
    └── ... (existing files)
```

---

## 11. Infrastructure Changes

### 11.1 New Docker Services

```yaml
# Add to existing docker-compose.yml
services:
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    volumes:
      - redis_data:/data
    command: redis-server --appendonly yes
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 3

volumes:
  redis_data:
```

### 11.2 New Dependencies

```toml
# Add to pyproject.toml
dependencies = [
    # ... existing ...
    "redis[hiredis]>=5.0",              # Redis client with C parser
]
```

### 11.3 New Environment Variables

```env
# Agent configuration
AGENT_REDIS_URL=redis://localhost:6379/0
AGENT_MAX_STEPS=5
AGENT_TOKEN_BUDGET=50000
AGENT_CONFIRMATION_TIMEOUT_SECONDS=300
AGENT_COST_THRESHOLD_USD=0.50

# Campaign configuration
CAMPAIGN_MAX_CONCURRENT_CALLS=1
CAMPAIGN_DEFAULT_TIMEZONE=America/New_York
CAMPAIGN_CALL_START_HOUR=9
CAMPAIGN_CALL_END_HOUR=17

# After-hours configuration
AFTER_HOURS_ENABLED=false
AFTER_HOURS_TIMEZONE=America/New_York
AFTER_HOURS_ESCALATION_PHONE=
AFTER_HOURS_REPORT_EMAIL=
```

---

## 12. Implementation Plan

### Release 1: Core Framework + Use Cases 1-3

#### Phase 1: Core Agent Framework

**Goal:** Build the shared state machine, tool registry, and Redis integration.

| # | Task | Files | Depends On |
|---|------|-------|------------|
| 1.1 | Define AgentState dataclass and status enum | `agents/state.py`, `agents/models.py` | — |
| 1.2 | Implement state machine engine (plan→act→reflect loop) | `agents/engine.py` | 1.1 |
| 1.3 | Implement safety module (budget enforcement, cycle detection) | `agents/safety.py` | 1.1 |
| 1.4 | Implement Planner node | `agents/nodes/planner.py` | 1.1 |
| 1.5 | Implement Executor node | `agents/nodes/executor.py` | 1.1, 1.7 |
| 1.6 | Implement Reflector node | `agents/nodes/reflector.py` | 1.1 |
| 1.7 | Implement tool registry + base tool interface | `agents/tools/registry.py` | 1.1 |
| 1.8 | Implement Clarify node | `agents/nodes/clarify.py` | 1.1 |
| 1.9 | Implement Synthesizer node | `agents/nodes/synthesizer.py` | 1.1 |
| 1.10 | Add Redis integration (state persistence, pub/sub) | `agents/memory.py` | 1.1 |
| 1.11 | Add Redis to Docker Compose | `docker-compose.yml` | — |
| 1.12 | Implement confirmation gate (WebSocket push + Redis pub/sub) | `agents/confirmation.py` | 1.10 |
| 1.13 | Add agent-specific structured logging | `logging_config.py` | 1.2 |
| 1.14 | Centralize all agent prompts | `agents/prompts.py` | — |
| 1.15 | Write unit tests for engine, safety, state | `tests/agents/` | 1.1-1.3 |

#### Phase 2: Tool Wrappers

**Goal:** Wrap existing ragsystem components as agent-callable tools.

| # | Task | Files | Depends On |
|---|------|-------|------------|
| 2.1 | Wrap retriever as `rag_retrieve` tool | `agents/tools/rag_tools.py` | 1.7 |
| 2.2 | Wrap generator as `rag_query` tool | `agents/tools/rag_tools.py` | 1.7 |
| 2.3 | Add `collection_query` tool (filtered retrieval) | `agents/tools/rag_tools.py` | 1.7 |
| 2.4 | Wrap voice manager as `voice_stt` and `voice_tts` tools | `agents/tools/voice_tools.py` | 1.7 |
| 2.5 | Wrap phone service as `phone_call` and `phone_status` tools | `agents/tools/phone_tools.py` | 1.7 |
| 2.6 | Define CRM adapter interface | `agents/adapters/crm.py` | — |
| 2.7 | Implement SQLite mock CRM | `agents/adapters/sqlite_crm.py` | 2.6 |
| 2.8 | Wrap CRM as `crm_read` and `crm_write` tools | `agents/tools/crm_tools.py` | 1.7, 2.6 |
| 2.9 | Register all tools in a default registry | `agents/tools/__init__.py` | 2.1-2.8 |
| 2.10 | Write integration tests for each tool wrapper | `tests/agents/tools/` | 2.1-2.8 |

#### Phase 3: Use Case 1 — Multi-Step Voice Query Resolution

**Goal:** Agentic RAG queries with iterative retrieval and voice I/O.

| # | Task | Files | Depends On |
|---|------|-------|------------|
| 3.1 | Implement UC1 orchestration (planner prompt, reflector logic) | `agents/usecases/query_resolution.py` | Phase 1, Phase 2 |
| 3.2 | Add `POST /agent/query` endpoint | `routers/agent.py` | 3.1 |
| 3.3 | Add `POST /agent/query/stream` SSE endpoint | `routers/agent.py` | 3.1 |
| 3.4 | Add `POST /agent/voice/query` endpoint | `routers/agent.py` | 3.1 |
| 3.5 | Add `WS /ws/agent` WebSocket endpoint | `routers/agent.py` | 3.1 |
| 3.6 | Add agent mode toggle to chat UI | `frontend/src/app/chat/page.tsx` | 3.2-3.3 |
| 3.7 | Build agent step viewer component | `frontend/src/components/agent-step-viewer.tsx` | 3.3 |
| 3.8 | Write end-to-end tests for UC1 | `tests/agents/usecases/test_query_resolution.py` | 3.1 |

#### Phase 4: Use Case 2 — Transfer Chain Orchestration

**Goal:** Multi-collection parallel retrieval with query routing.

| # | Task | Files | Depends On |
|---|------|-------|------------|
| 4.1 | Implement collection discovery from ChromaDB metadata | `agents/usecases/transfer_chain.py` | Phase 2 |
| 4.2 | Implement Router Agent (prompt, classification logic) | `agents/usecases/transfer_chain.py` | Phase 1 |
| 4.3 | Implement parallel retrieval executor (asyncio.gather) | `agents/usecases/transfer_chain.py` | 4.1, 2.3 |
| 4.4 | Implement Merger/Synthesizer (dedup, conflict resolution) | `agents/usecases/transfer_chain.py` | Phase 1 |
| 4.5 | Wire into existing `/agent/query` endpoint (auto-detected when multi-collection) | `routers/agent.py` | 4.1-4.4 |
| 4.6 | Update agent step viewer for parallel steps | `frontend/src/components/agent-step-viewer.tsx` | 4.3 |
| 4.7 | Write tests for routing + parallel retrieval | `tests/agents/usecases/test_transfer_chain.py` | 4.1-4.4 |

#### Phase 5: Use Case 3 — Outbound Campaign Agent

**Goal:** Campaign orchestration with pre-call research and post-call logging.

| # | Task | Files | Depends On |
|---|------|-------|------------|
| 5.1 | Define campaign data models | `agents/models.py` | — |
| 5.2 | Implement Research Agent | `agents/usecases/outbound_campaign.py` | Phase 1, 2.1, 2.8 |
| 5.3 | Implement Script Planner Agent | `agents/usecases/outbound_campaign.py` | Phase 1 |
| 5.4 | Implement Post-Call Agent | `agents/usecases/outbound_campaign.py` | Phase 1, 2.5, 2.8 |
| 5.5 | Implement Campaign Manager (orchestration, scheduling) | `agents/campaign.py` | 5.1-5.4 |
| 5.6 | Add campaign API endpoints | `routers/campaign.py` | 5.5 |
| 5.7 | Build confirmation modal component | `frontend/src/components/confirmation-modal.tsx` | — |
| 5.8 | Build campaign builder page | `frontend/src/app/campaigns/page.tsx` | 5.6, 5.7 |
| 5.9 | Build campaign status/progress component | `frontend/src/components/campaign-status.tsx` | 5.6 |
| 5.10 | Write end-to-end tests for campaign flow | `tests/agents/usecases/test_outbound_campaign.py` | 5.1-5.5 |

#### Phase 6: Integration & Polish (Release 1)

| # | Task | Files | Depends On |
|---|------|-------|------------|
| 6.1 | Build agent dashboard page (overview of all agent activity) | `frontend/src/app/agents/page.tsx` | Phases 3-5 |
| 6.2 | Add agent API client to frontend | `frontend/src/lib/agent-api.ts` | Phases 3-5 |
| 6.3 | Update server.py to register agent routers | `server.py` | Phases 3-5 |
| 6.4 | Update config.py with agent environment variables | `config.py` | — |
| 6.5 | Update docker-compose.yml with all new services | `docker-compose.yml` | 1.11 |
| 6.6 | Full integration test suite | `tests/agents/test_integration.py` | All above |

---

### Release 2: Use Cases 4-5

#### Phase 7: Use Case 4 — Document Intake & Qualification

| # | Task | Files | Depends On |
|---|------|-------|------------|
| 7.1 | Define qualification models (template, fields, rules) | `agents/models.py` | Release 1 |
| 7.2 | Implement Classifier Agent | `agents/usecases/intake_qualification.py` | Release 1 |
| 7.3 | Implement Interviewer Agent (multi-turn voice Q&A) | `agents/usecases/intake_qualification.py` | Release 1 |
| 7.4 | Implement Eligibility Agent | `agents/usecases/intake_qualification.py` | Release 1 |
| 7.5 | Define Scheduler adapter interface | `agents/adapters/scheduler.py` | — |
| 7.6 | Implement SQLite mock scheduler | `agents/adapters/sqlite_scheduler.py` | 7.5 |
| 7.7 | Implement Scheduler Agent | `agents/usecases/intake_qualification.py` | 7.5, 7.6 |
| 7.8 | Wrap scheduler as tools | `agents/tools/schedule_tools.py` | 7.5 |
| 7.9 | Add intake endpoints | `routers/agent.py` | 7.2-7.7 |
| 7.10 | Write tests | `tests/agents/usecases/test_intake_qualification.py` | 7.2-7.7 |

#### Phase 8: Use Case 5 — After-Hours Autonomous Voice Agent

| # | Task | Files | Depends On |
|---|------|-------|------------|
| 8.1 | Define business hours config and escalation rules | `agents/models.py` | Release 1 |
| 8.2 | Implement Greeting/Intent Agent | `agents/usecases/after_hours.py` | Release 1 |
| 8.3 | Implement Triage Agent (escalation rule evaluation) | `agents/usecases/after_hours.py` | 8.1 |
| 8.4 | Implement Capture Agent | `agents/usecases/after_hours.py` | Release 1 |
| 8.5 | Implement Resolution Agent (reuses UC1 engine) | `agents/usecases/after_hours.py` | UC1 |
| 8.6 | Implement Reporting Agent (aggregation, LLM summary) | `agents/usecases/after_hours.py` | 8.1 |
| 8.7 | Add after-hours detection middleware | `server.py` | 8.1 |
| 8.8 | Add morning report endpoints | `routers/agent.py` | 8.6 |
| 8.9 | Build call logs page | `frontend/src/app/calls/page.tsx` | 8.8 |
| 8.10 | Build morning report viewer | `frontend/src/components/morning-report.tsx` | 8.8 |
| 8.11 | Write tests | `tests/agents/usecases/test_after_hours.py` | 8.2-8.6 |

#### Phase 9: Release 2 Integration

| # | Task | Files | Depends On |
|---|------|-------|------------|
| 9.1 | Update agent dashboard with UC4 + UC5 metrics | `frontend/src/app/agents/page.tsx` | Phases 7-8 |
| 9.2 | Add scheduled report delivery (cron or background task) | `agents/usecases/after_hours.py` | 8.6 |
| 9.3 | Full regression test suite | `tests/agents/` | All |
| 9.4 | Update environment configuration docs | `config.py` | All |

---

## 13. Success Criteria

### Release 1

| Metric | Target |
|--------|--------|
| UC1: First-call resolution rate (agentic vs single-shot) | >20% improvement |
| UC1: Avg retrieval confidence on multi-step | >0.5 (vs 0.3 threshold) |
| UC1: Latency (voice query, end-to-end) | <5 seconds to first audio |
| UC2: Multi-collection routing accuracy | >85% correct routing |
| UC2: Parallel retrieval overhead vs sequential | <1.5x single query time |
| UC3: Campaign execution (research + script + call) | <60 seconds per contact |
| UC3: Post-call data extraction accuracy | >80% correct fields |
| Agent framework: Step budget enforcement | 100% — never exceeds 5 steps |
| Agent framework: Confirmation gate reliability | 100% — write ops always gated |
| Test coverage | >80% for agents/ module |

### Release 2

| Metric | Target |
|--------|--------|
| UC4: Qualification field collection rate | >90% required fields captured |
| UC4: Eligibility decision accuracy | >85% match with human review |
| UC4: Avg intake duration (voice) | <5 minutes for standard cases |
| UC5: After-hours call resolution rate | >60% resolved without human |
| UC5: Escalation accuracy (urgent correctly flagged) | >95% |
| UC5: Morning report delivery | Every business day by 7:30 AM |

---

## 14. Key Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| Custom state machine has edge cases LangGraph handles | Agent hangs or loops | Port safety patterns (budget, cycle detection) from agenticworkflow; extensive testing |
| Redis downtime loses agent state mid-conversation | Broken agent session | Graceful fallback to in-memory state; Redis persistence (AOF enabled) |
| ElevenLabs phone agent webhook latency | Slow voice responses during calls | Pre-compute RAG context before call; cache common queries |
| LLM cost per agent run (multiple LLM calls per query) | Higher than expected costs | Hard 5-step cap; token budget; cost logging; alert threshold ($0.50/query) |
| Multi-turn voice interviews are unreliable (STT errors) | Poor intake data quality | Confirmation step after each answer; allow corrections; fallback to text |
| Parallel retrieval returns conflicting information | Confusing synthesized answers | Merger agent explicitly trained to flag contradictions; cite sources per department |
| Campaign manager processes contacts too slowly | Campaign takes hours | Configurable concurrency; batch pre-research; async processing |
| After-hours agent misclassifies urgent calls | Missed emergencies | Conservative escalation rules; keyword-based fast path; human notification on all escalations |

---

## 15. Agent Count Summary

| Use Case | Agents | Roles |
|----------|--------|-------|
| UC1: Multi-Step Query Resolution | 3 | Planner, Retrieval Executor, Synthesizer/Reflector |
| UC2: Transfer Chain Orchestration | 5 | Router, Retriever A, Retriever B, Retriever C, Merger/Synthesizer |
| UC3: Outbound Campaign | 4 | Research, Script Planner, Phone Agent, Post-Call |
| UC4: Intake & Qualification | 4 | Classifier, Interviewer, Eligibility, Scheduler |
| UC5: After-Hours Autonomous | 5 | Greeting/Intent, Triage, Resolution, Capture, Reporting |
| **Total** | **21 roles** | **12-14 distinct implementations** (with reuse) |

### Reuse Map

| Shared Implementation | Used In |
|-----------------------|---------|
| Planner node | UC1, UC2 (router variant), UC3 (research + script), UC4 (classifier), UC5 (triage) |
| Executor node | All use cases |
| Reflector node | UC1, UC2 (merger variant), UC5 (resolution) |
| Synthesizer node | All use cases |
| Clarify node | UC1, UC4 (interviewer) |
| RAG retrieve tool | UC1, UC2, UC3, UC4, UC5 |
| CRM tools | UC3, UC4, UC5 |
| Voice tools | UC1, UC4, UC5 |
| Phone tools | UC3, UC5 |

---

## 16. Tech Stack Additions

| Component | Choice | Rationale |
|-----------|--------|-----------|
| Agent state machine | Custom Python (async) | No framework dependency, full control, ports agenticworkflow patterns |
| Agent memory | Redis 7 (hiredis) | Cross-turn persistence, pub/sub for confirmations, fast |
| CRM adapter | Abstract interface + SQLite mock | Pluggable for future HubSpot/Salesforce integration |
| Scheduler adapter | Abstract interface + SQLite mock | Pluggable for future Google Calendar/Calendly integration |
| Confirmation UX | WebSocket push notifications | Real-time approval prompts, uses existing WS infrastructure |
| Observability | Structured JSON logging (python-json-logger) | Already in project, extended with agent-specific fields |
