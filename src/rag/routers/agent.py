"""Agent router — endpoints for agentic query resolution."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from rag.auth import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/agent", tags=["agent"])


# --- Request/Response models ---


class AgentQueryRequest(BaseModel):
    query: str
    session_id: str = ""
    history: list[dict[str, str]] = Field(default_factory=list)
    max_steps: int = 5
    use_case: str = "auto"  # "auto", "query_resolution", "transfer_chain"
    vertical: str = "autotrader"


class AgentStepEvent(BaseModel):
    node: str
    step: int = 0
    tool: str | None = None
    tool_args: dict | None = None
    reasoning: str = ""
    verdict: str = ""
    summary: str = ""
    error: str | None = None
    latency_ms: float = 0.0


class AgentQueryResponse(BaseModel):
    agent_id: str
    answer: str
    steps: list[dict] = Field(default_factory=list)
    step_count: int = 0
    status: str = "done"
    tokens_total: int = 0


# --- Endpoints ---


def _build_use_case(req: AgentQueryRequest):
    """Select the right use case handler based on request."""
    if req.use_case == "transfer_chain":
        from rag.agents.usecases.transfer_chain import TransferChainUseCase
        return TransferChainUseCase()
    # Default: query_resolution
    from rag.agents.usecases.query_resolution import QueryResolutionUseCase
    return QueryResolutionUseCase(max_steps=req.max_steps)


@router.post("/query", response_model=AgentQueryResponse)
async def agent_query(
    req: AgentQueryRequest,
    current_user: str = Depends(get_current_user),
):
    """Run an agentic multi-step query (non-streaming)."""
    uc = _build_use_case(req)
    state = await uc.run(
        query=req.query,
        session_id=req.session_id,
        history=req.history,
        vertical=req.vertical,
    )

    return AgentQueryResponse(
        agent_id=state.agent_id,
        answer=state.final_answer,
        steps=state.steps,
        step_count=state.step_count,
        status=state.status.value,
        tokens_total=state.tokens_total,
    )


@router.post("/query/stream")
async def agent_query_stream(
    req: AgentQueryRequest,
    current_user: str = Depends(get_current_user),
):
    """Run an agentic multi-step query with SSE streaming."""
    uc = _build_use_case(req)

    async def event_stream():
        async for event in uc.run_stream(
            query=req.query,
            session_id=req.session_id,
            history=req.history,
            vertical=req.vertical,
        ):
            yield f"data: {json.dumps(event, default=str)}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/voice/query")
async def agent_voice_query(
    req: AgentQueryRequest,
    current_user: str = Depends(get_current_user),
):
    """Audio-in, audio-out agentic query (transcribe → agent → TTS)."""
    uc = _build_use_case(req)
    state = await uc.run(
        query=req.query,
        session_id=req.session_id,
        history=req.history,
        vertical=req.vertical,
    )

    return AgentQueryResponse(
        agent_id=state.agent_id,
        answer=state.final_answer,
        steps=state.steps,
        step_count=state.step_count,
        status=state.status.value,
        tokens_total=state.tokens_total,
    )


@router.get("/verticals")
async def list_verticals():
    """Return available verticals for the frontend dropdown."""
    from rag.agents.verticals import get_vertical_list
    return get_vertical_list()


@router.post("/confirm/{agent_id}")
async def agent_confirm(
    agent_id: str,
    approved: bool = True,
    current_user: str = Depends(get_current_user),
):
    """Approve or reject a pending agent confirmation."""
    from rag.agents.confirmation import ConfirmationGate
    from rag.agents.memory import AgentMemoryStore

    memory = AgentMemoryStore()
    gate = ConfirmationGate(memory)
    result = await gate.resolve(agent_id, approved)
    return {"agent_id": agent_id, "resolved": result, "approved": approved}


@router.websocket("/ws")
async def agent_websocket(ws: WebSocket):
    """Real-time bidirectional agent interaction via WebSocket.

    Client sends: {"type": "query", "query": "...", "session_id": "...", "use_case": "auto"}
                  {"type": "confirm", "agent_id": "...", "approved": true}
    Server sends: {"type": "step", "data": {...}}
                  {"type": "done", "data": {"answer": "...", "steps": N}}
                  {"type": "error", "data": {"error": "..."}}
                  {"type": "clarify", "data": {"question": "..."}}
                  {"type": "confirmation_required", "data": {"agent_id": "...", "tool_name": "...", ...}}
    """
    await ws.accept()
    logger.info("Agent WebSocket connected")

    try:
        while True:
            raw = await ws.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await ws.send_json({"type": "error", "data": {"error": "Invalid JSON"}})
                continue

            msg_type = msg.get("type")

            if msg_type == "query":
                req = AgentQueryRequest(
                    query=msg.get("query", ""),
                    session_id=msg.get("session_id", ""),
                    max_steps=msg.get("max_steps", 5),
                    use_case=msg.get("use_case", "auto"),
                    vertical=msg.get("vertical", "autotrader"),
                )
                uc = _build_use_case(req)
                try:
                    async for event in uc.run_stream(
                        query=req.query,
                        session_id=req.session_id,
                        history=req.history,
                        vertical=req.vertical,
                    ):
                        await ws.send_json(event)
                except Exception as e:
                    logger.error("Agent WS query error: %s", e, exc_info=True)
                    await ws.send_json({"type": "error", "data": {"error": str(e)}})

            elif msg_type == "confirm":
                from rag.agents.confirmation import ConfirmationGate
                from rag.agents.memory import AgentMemoryStore

                agent_id = msg.get("agent_id", "")
                approved = msg.get("approved", False)
                memory = AgentMemoryStore()
                gate = ConfirmationGate(memory)
                result = await gate.resolve(agent_id, approved)
                await ws.send_json({
                    "type": "confirmation_resolved",
                    "data": {"agent_id": agent_id, "resolved": result, "approved": approved},
                })

            elif msg_type == "ping":
                await ws.send_json({"type": "pong"})

            else:
                await ws.send_json({"type": "error", "data": {"error": f"Unknown message type: {msg_type}"}})

    except WebSocketDisconnect:
        logger.info("Agent WebSocket disconnected")
