"""Agent tool registry factory."""

from rag.agents.tools.crm_tools import register_crm_tools
from rag.agents.tools.phone_tools import register_phone_tools
from rag.agents.tools.rag_tools import register_rag_tools
from rag.agents.tools.registry import ToolRegistry
from rag.agents.tools.scheduler_tools import register_scheduler_tools
from rag.agents.tools.voice_tools import register_voice_tools


def create_default_registry() -> ToolRegistry:
    """Create a ToolRegistry with all available tools registered."""
    registry = ToolRegistry()
    register_rag_tools(registry)
    register_voice_tools(registry)
    register_phone_tools(registry)
    register_crm_tools(registry)
    register_scheduler_tools(registry)
    return registry
