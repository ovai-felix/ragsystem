"""Tool registry — register, lookup, validate, and describe agent tools."""

from __future__ import annotations

import logging
from typing import Any, Callable, Coroutine

from rag.agents.models import ToolDefinition

logger = logging.getLogger(__name__)


class ToolRegistry:
    """Central registry for agent-callable tools."""

    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(
        self,
        name: str,
        description: str,
        parameters: dict[str, Any],
        handler: Callable[..., Coroutine],
        read_only: bool = True,
        use_cases: list[str] | None = None,
    ) -> None:
        """Register a tool with its handler."""
        tool = ToolDefinition(
            name=name,
            description=description,
            parameters=parameters,
            handler=handler,
            read_only=read_only,
            use_cases=use_cases or [],
        )
        self._tools[name] = tool
        logger.debug("Registered tool: %s (read_only=%s)", name, read_only)

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def list_tools(self, use_case: str | None = None) -> list[ToolDefinition]:
        """List tools, optionally filtered by use case."""
        if use_case:
            return [t for t in self._tools.values() if use_case in t.use_cases or not t.use_cases]
        return list(self._tools.values())

    def describe_all(self, use_case: str | None = None) -> str:
        """Produce a text description of all tools for the planner prompt."""
        tools = self.list_tools(use_case)
        if not tools:
            return "(no tools available)"

        parts = []
        for tool in tools:
            params_desc = ", ".join(
                f"{k}: {v.get('type', 'any')}"
                for k, v in tool.parameters.get("properties", {}).items()
            )
            required = tool.parameters.get("required", [])
            parts.append(
                f"- {tool.name}: {tool.description}\n"
                f"  Parameters: ({params_desc})\n"
                f"  Required: {required}\n"
                f"  Read-only: {tool.read_only}"
            )
        return "\n".join(parts)

    def validate_args(self, name: str, args: dict[str, Any]) -> list[str]:
        """Validate tool arguments against schema. Returns list of errors."""
        tool = self.get(name)
        if not tool:
            return [f"Unknown tool: {name}"]

        errors = []
        required = tool.parameters.get("required", [])
        for param in required:
            if param not in args:
                errors.append(f"Missing required parameter: {param}")
        return errors

    @property
    def tool_count(self) -> int:
        return len(self._tools)
