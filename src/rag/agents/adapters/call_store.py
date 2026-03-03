"""Call store adapter — abstract base class for after-hours call storage."""

from __future__ import annotations

from abc import ABC, abstractmethod

from rag.agents.models import CallSummary


class CallStoreAdapter(ABC):
    """Abstract call store interface for after-hours agent."""

    @abstractmethod
    async def save_call(self, call: CallSummary) -> CallSummary: ...

    @abstractmethod
    async def get_calls(
        self, date: str = "", limit: int = 50
    ) -> list[CallSummary]: ...

    @abstractmethod
    async def get_escalated_calls(
        self, date: str = ""
    ) -> list[CallSummary]: ...

    @abstractmethod
    async def close(self) -> None: ...
