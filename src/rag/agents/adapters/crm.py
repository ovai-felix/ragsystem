"""CRM adapter — abstract base class for CRM integrations."""

from __future__ import annotations

from abc import ABC, abstractmethod

from rag.agents.models import Contact, Interaction


class CRMAdapter(ABC):
    """Abstract CRM interface for agent use."""

    @abstractmethod
    async def get_contact(self, contact_id: str) -> Contact | None: ...

    @abstractmethod
    async def search_contacts(self, query: str, limit: int = 10) -> list[Contact]: ...

    @abstractmethod
    async def create_contact(self, contact: Contact) -> Contact: ...

    @abstractmethod
    async def update_contact(self, contact: Contact) -> Contact: ...

    @abstractmethod
    async def get_interactions(self, contact_id: str, limit: int = 20) -> list[Interaction]: ...

    @abstractmethod
    async def add_interaction(self, interaction: Interaction) -> Interaction: ...

    @abstractmethod
    async def close(self) -> None: ...
