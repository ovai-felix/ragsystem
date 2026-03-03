"""SQLite-backed CRM adapter with demo data."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import aiosqlite

from rag.agents.adapters.crm import CRMAdapter
from rag.agents.models import Contact, Interaction

logger = logging.getLogger(__name__)

CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS contacts (
    contact_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT,
    phone TEXT,
    company TEXT,
    role TEXT,
    tags TEXT DEFAULT '[]',
    metadata TEXT DEFAULT '{}',
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS interactions (
    interaction_id TEXT PRIMARY KEY,
    contact_id TEXT NOT NULL,
    interaction_type TEXT,
    summary TEXT,
    outcome TEXT,
    metadata TEXT DEFAULT '{}',
    timestamp TEXT,
    FOREIGN KEY (contact_id) REFERENCES contacts(contact_id)
);
"""

DEMO_CONTACTS = [
    Contact(contact_id="c001", name="Alice Chen", email="alice@acmecorp.com", phone="+15551001001", company="Acme Corp", role="VP Engineering", tags=["enterprise", "tech"]),
    Contact(contact_id="c002", name="Bob Martinez", email="bob@globaltech.io", phone="+15551002002", company="GlobalTech", role="CTO", tags=["startup", "ai"]),
    Contact(contact_id="c003", name="Carol Patel", email="carol@megahealth.com", phone="+15551003003", company="MegaHealth", role="Director of Operations", tags=["healthcare", "enterprise"]),
    Contact(contact_id="c004", name="David Kim", email="david@finserve.com", phone="+15551004004", company="FinServe", role="Head of Innovation", tags=["fintech", "compliance"]),
    Contact(contact_id="c005", name="Eva Johansson", email="eva@nordicai.se", phone="+15551005005", company="Nordic AI", role="CEO", tags=["ai", "startup"]),
    Contact(contact_id="c006", name="Frank Wu", email="frank@retailplus.com", phone="+15551006006", company="RetailPlus", role="VP Technology", tags=["retail", "ecommerce"]),
    Contact(contact_id="c007", name="Grace Okafor", email="grace@edutechng.com", phone="+15551007007", company="EduTech Nigeria", role="Product Manager", tags=["edtech", "emerging"]),
    Contact(contact_id="c008", name="Henry Thompson", email="henry@lawbridge.com", phone="+15551008008", company="LawBridge", role="Managing Partner", tags=["legal", "enterprise"]),
    Contact(contact_id="c009", name="Irene Volkov", email="irene@dataflow.io", phone="+15551009009", company="DataFlow", role="Head of Data", tags=["data", "analytics"]),
    Contact(contact_id="c010", name="James Park", email="james@automate.ai", phone="+15551010010", company="AutomateAI", role="Founder", tags=["ai", "automation"]),
]


class SQLiteCRMAdapter(CRMAdapter):
    """SQLite-backed CRM for development and demo."""

    def __init__(self, db_path: str | Path = "data/crm.db") -> None:
        self.db_path = str(db_path)
        self._initialized = False

    async def _ensure_init(self) -> None:
        if self._initialized:
            return
        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript(CREATE_TABLES)
            # Seed demo data if empty
            cursor = await db.execute("SELECT COUNT(*) FROM contacts")
            row = await cursor.fetchone()
            if row[0] == 0:
                await self._seed_demo_data(db)
            await db.commit()
        self._initialized = True
        logger.info("CRM initialized (db=%s)", self.db_path)

    async def _seed_demo_data(self, db: aiosqlite.Connection) -> None:
        for c in DEMO_CONTACTS:
            await db.execute(
                "INSERT INTO contacts (contact_id, name, email, phone, company, role, tags, metadata, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (c.contact_id, c.name, c.email, c.phone, c.company, c.role, json.dumps(c.tags), json.dumps(c.metadata), c.created_at),
            )
        logger.info("Seeded %d demo contacts", len(DEMO_CONTACTS))

    async def get_contact(self, contact_id: str) -> Contact | None:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM contacts WHERE contact_id = ?", (contact_id,))
            row = await cursor.fetchone()
            return _row_to_contact(row) if row else None

    async def search_contacts(self, query: str, limit: int = 10) -> list[Contact]:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM contacts WHERE name LIKE ? OR company LIKE ? OR email LIKE ? OR tags LIKE ? LIMIT ?",
                (f"%{query}%", f"%{query}%", f"%{query}%", f"%{query}%", limit),
            )
            rows = await cursor.fetchall()
            return [_row_to_contact(r) for r in rows]

    async def create_contact(self, contact: Contact) -> Contact:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO contacts (contact_id, name, email, phone, company, role, tags, metadata, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (contact.contact_id, contact.name, contact.email, contact.phone, contact.company, contact.role, json.dumps(contact.tags), json.dumps(contact.metadata), contact.created_at),
            )
            await db.commit()
        return contact

    async def update_contact(self, contact: Contact) -> Contact:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "UPDATE contacts SET name=?, email=?, phone=?, company=?, role=?, tags=?, metadata=? WHERE contact_id=?",
                (contact.name, contact.email, contact.phone, contact.company, contact.role, json.dumps(contact.tags), json.dumps(contact.metadata), contact.contact_id),
            )
            await db.commit()
        return contact

    async def get_interactions(self, contact_id: str, limit: int = 20) -> list[Interaction]:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM interactions WHERE contact_id = ? ORDER BY timestamp DESC LIMIT ?",
                (contact_id, limit),
            )
            rows = await cursor.fetchall()
            return [_row_to_interaction(r) for r in rows]

    async def add_interaction(self, interaction: Interaction) -> Interaction:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT INTO interactions (interaction_id, contact_id, interaction_type, summary, outcome, metadata, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (interaction.interaction_id, interaction.contact_id, interaction.interaction_type, interaction.summary, interaction.outcome, json.dumps(interaction.metadata), interaction.timestamp),
            )
            await db.commit()
        return interaction

    async def close(self) -> None:
        pass  # aiosqlite connections are per-operation


def _row_to_contact(row) -> Contact:
    return Contact(
        contact_id=row["contact_id"],
        name=row["name"],
        email=row["email"] or "",
        phone=row["phone"] or "",
        company=row["company"] or "",
        role=row["role"] or "",
        tags=json.loads(row["tags"]) if row["tags"] else [],
        metadata=json.loads(row["metadata"]) if row["metadata"] else {},
        created_at=row["created_at"] or "",
    )


def _row_to_interaction(row) -> Interaction:
    return Interaction(
        interaction_id=row["interaction_id"],
        contact_id=row["contact_id"],
        interaction_type=row["interaction_type"] or "",
        summary=row["summary"] or "",
        outcome=row["outcome"] or "",
        metadata=json.loads(row["metadata"]) if row["metadata"] else {},
        timestamp=row["timestamp"] or "",
    )
