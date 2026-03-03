"""Scheduler adapter — abstract base class for appointment scheduling."""

from __future__ import annotations

from abc import ABC, abstractmethod

from rag.agents.models import Appointment, QualificationTemplate, TimeSlot


class SchedulerAdapter(ABC):
    """Abstract scheduler interface for agent use."""

    @abstractmethod
    async def get_available_slots(
        self, category: str = "", date: str = "", limit: int = 10
    ) -> list[TimeSlot]: ...

    @abstractmethod
    async def create_appointment(self, appointment: Appointment) -> Appointment: ...

    @abstractmethod
    async def cancel_appointment(self, appointment_id: str) -> bool: ...

    @abstractmethod
    async def get_appointment(self, appointment_id: str) -> Appointment | None: ...

    @abstractmethod
    async def list_appointments(
        self, session_id: str = "", limit: int = 20
    ) -> list[Appointment]: ...

    @abstractmethod
    async def get_template_by_category(
        self, category: str
    ) -> QualificationTemplate | None: ...

    @abstractmethod
    async def close(self) -> None: ...
