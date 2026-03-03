"""Tests for the tool registry."""

import pytest

from rag.agents.tools.registry import ToolRegistry


async def dummy_handler(**kwargs):
    return {"result": kwargs}


class TestToolRegistry:
    def test_register_and_get(self):
        reg = ToolRegistry()
        reg.register(
            name="test_tool",
            description="A test tool",
            parameters={"type": "object", "properties": {"q": {"type": "string"}}, "required": ["q"]},
            handler=dummy_handler,
        )
        tool = reg.get("test_tool")
        assert tool is not None
        assert tool.name == "test_tool"
        assert tool.read_only is True

    def test_get_nonexistent(self):
        reg = ToolRegistry()
        assert reg.get("nonexistent") is None

    def test_tool_count(self):
        reg = ToolRegistry()
        assert reg.tool_count == 0
        reg.register("a", "desc", {}, dummy_handler)
        reg.register("b", "desc", {}, dummy_handler)
        assert reg.tool_count == 2

    def test_list_tools_all(self):
        reg = ToolRegistry()
        reg.register("a", "A tool", {}, dummy_handler, use_cases=["uc1"])
        reg.register("b", "B tool", {}, dummy_handler, use_cases=["uc2"])
        reg.register("c", "C tool", {}, dummy_handler)
        assert len(reg.list_tools()) == 3

    def test_list_tools_by_use_case(self):
        reg = ToolRegistry()
        reg.register("a", "A tool", {}, dummy_handler, use_cases=["uc1"])
        reg.register("b", "B tool", {}, dummy_handler, use_cases=["uc2"])
        reg.register("c", "C tool", {}, dummy_handler)  # No use_case = available to all

        uc1_tools = reg.list_tools(use_case="uc1")
        names = [t.name for t in uc1_tools]
        assert "a" in names
        assert "c" in names  # No use_case restriction means available to all
        assert "b" not in names

    def test_describe_all(self):
        reg = ToolRegistry()
        reg.register(
            "rag_retrieve",
            "Search documents",
            {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
            dummy_handler,
        )
        desc = reg.describe_all()
        assert "rag_retrieve" in desc
        assert "Search documents" in desc
        assert "query" in desc

    def test_describe_empty(self):
        reg = ToolRegistry()
        desc = reg.describe_all()
        assert "no tools" in desc.lower()

    def test_validate_args_ok(self):
        reg = ToolRegistry()
        reg.register(
            "tool",
            "desc",
            {"type": "object", "properties": {"q": {"type": "string"}}, "required": ["q"]},
            dummy_handler,
        )
        errors = reg.validate_args("tool", {"q": "test"})
        assert errors == []

    def test_validate_args_missing_required(self):
        reg = ToolRegistry()
        reg.register(
            "tool",
            "desc",
            {"type": "object", "properties": {"q": {"type": "string"}}, "required": ["q"]},
            dummy_handler,
        )
        errors = reg.validate_args("tool", {})
        assert len(errors) == 1
        assert "Missing" in errors[0]

    def test_validate_args_unknown_tool(self):
        reg = ToolRegistry()
        errors = reg.validate_args("nonexistent", {})
        assert len(errors) == 1
        assert "Unknown" in errors[0]

    def test_register_non_read_only(self):
        reg = ToolRegistry()
        reg.register("write_tool", "Writes stuff", {}, dummy_handler, read_only=False)
        tool = reg.get("write_tool")
        assert tool is not None
        assert tool.read_only is False
