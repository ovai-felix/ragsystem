"""Executor node — runs the tool selected by the planner."""

from __future__ import annotations

import logging
import time
from typing import TYPE_CHECKING, Any

from rag.agents.models import AgentState, AgentStatus, ToolResult

if TYPE_CHECKING:
    from rag.agents.tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


class ExecutorNode:
    """Looks up and executes a tool, returns ToolResult."""

    async def run(
        self,
        state: AgentState,
        tool_registry: ToolRegistry,
    ) -> AgentState:
        state.set_status(AgentStatus.EXECUTING)

        plan = state.current_plan
        if not plan or not plan.tool_name:
            state.add_step(node="executor", error="No tool specified in plan")
            return state

        tool_def = tool_registry.get(plan.tool_name)
        if not tool_def:
            result = ToolResult(
                tool_name=plan.tool_name,
                success=False,
                error=f"Unknown tool: {plan.tool_name}",
            )
            state.add_step(node="executor", tool=plan.tool_name, error=result.error)
            return state

        # Non-read-only tools require confirmation
        if not tool_def.read_only and not state.pending_confirmation:
            state.pending_confirmation = {
                "tool_name": plan.tool_name,
                "tool_args": plan.tool_args,
                "description": f"Execute {plan.tool_name} with {plan.tool_args}",
            }
            state.set_status(AgentStatus.CLARIFYING)
            state.add_step(
                node="executor",
                tool=plan.tool_name,
                awaiting_confirmation=True,
            )
            logger.info("Confirmation required for %s (agent=%s)", plan.tool_name, state.agent_id)
            return state

        # Clear any pending confirmation (it was approved)
        state.pending_confirmation = None

        # Auto-inject vertical filter for RAG tools
        _RAG_TOOLS = {"rag_retrieve", "rag_query", "collection_query"}
        args = dict(plan.tool_args)
        if state.vertical and plan.tool_name in _RAG_TOOLS:
            filters = args.get("filters") or {}
            filters["vertical"] = state.vertical
            args["filters"] = filters

        # Execute the tool
        t0 = time.perf_counter()
        try:
            result = await _execute_tool(tool_def, args)
        except Exception as e:
            result = ToolResult(
                tool_name=plan.tool_name,
                success=False,
                error=str(e),
            )
        latency_ms = (time.perf_counter() - t0) * 1000

        state.add_step(
            node="executor",
            tool=plan.tool_name,
            tool_args=plan.tool_args,
            success=result.success,
            error=result.error,
            latency_ms=round(latency_ms, 1),
        )

        # Store result for reflector
        state.structured_data["last_tool_result"] = {
            "tool_name": result.tool_name,
            "success": result.success,
            "data": _serialize_result(result.data),
            "error": result.error,
        }

        logger.info(
            "Executor: %s %s (%.1fms, agent=%s)",
            plan.tool_name,
            "OK" if result.success else "FAILED",
            latency_ms,
            state.agent_id,
        )

        return state


async def _execute_tool(tool_def: Any, args: dict) -> ToolResult:
    """Call the tool handler with provided arguments."""
    handler = tool_def.handler
    if handler is None:
        return ToolResult(tool_name=tool_def.name, success=False, error="No handler registered")

    t0 = time.perf_counter()
    data = await handler(**args)
    latency_ms = (time.perf_counter() - t0) * 1000

    return ToolResult(
        tool_name=tool_def.name,
        success=True,
        data=data,
        latency_ms=latency_ms,
    )


def _serialize_result(data: Any) -> Any:
    """Best-effort serialization of tool results for state storage."""
    if data is None:
        return None
    if isinstance(data, (str, int, float, bool)):
        return data
    if isinstance(data, (list, tuple)):
        return [_serialize_result(item) for item in data[:20]]  # Limit list size
    if isinstance(data, dict):
        return {k: _serialize_result(v) for k, v in list(data.items())[:50]}
    if hasattr(data, "__dict__"):
        return {k: _serialize_result(v) for k, v in vars(data).items() if not k.startswith("_")}
    return str(data)[:500]
