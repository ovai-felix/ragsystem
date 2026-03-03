"""SQLite-backed call store adapter with demo data."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from pathlib import Path

import aiosqlite

from rag.agents.adapters.call_store import CallStoreAdapter
from rag.agents.models import CallSummary

logger = logging.getLogger(__name__)

CREATE_TABLES = """
CREATE TABLE IF NOT EXISTS call_summaries (
    call_id TEXT PRIMARY KEY,
    phone TEXT DEFAULT '',
    intent TEXT DEFAULT '',
    triage_priority TEXT DEFAULT 'normal',
    summary TEXT DEFAULT '',
    resolution TEXT DEFAULT '',
    escalated INTEGER DEFAULT 0,
    crm_logged INTEGER DEFAULT 0,
    timestamp TEXT
);
"""


def _generate_demo_calls() -> list[CallSummary]:
    """Generate 5 demo after-hours calls."""
    now = datetime.utcnow()
    return [
        CallSummary(
            call_id="call-001",
            phone="+15551111111",
            intent="resolve",
            triage_priority="normal",
            summary="Caller asked about office hours and location",
            resolution="Provided office address and business hours",
            escalated=False,
            crm_logged=True,
            timestamp=(now - timedelta(hours=12)).isoformat(),
        ),
        CallSummary(
            call_id="call-002",
            phone="+15552222222",
            intent="escalate",
            triage_priority="urgent",
            summary="Caller reported a burst pipe in their apartment unit",
            resolution="",
            escalated=True,
            crm_logged=True,
            timestamp=(now - timedelta(hours=10)).isoformat(),
        ),
        CallSummary(
            call_id="call-003",
            phone="+15553333333",
            intent="capture",
            triage_priority="normal",
            summary="Caller wants to apply for rental assistance program",
            resolution="Captured contact info and preferred callback time",
            escalated=False,
            crm_logged=True,
            timestamp=(now - timedelta(hours=8)).isoformat(),
        ),
        CallSummary(
            call_id="call-004",
            phone="+15554444444",
            intent="resolve",
            triage_priority="normal",
            summary="Caller asked about document requirements for housing application",
            resolution="Listed required documents: ID, proof of income, bank statements",
            escalated=False,
            crm_logged=False,
            timestamp=(now - timedelta(hours=6)).isoformat(),
        ),
        CallSummary(
            call_id="call-005",
            phone="+15555555555",
            intent="escalate",
            triage_priority="high",
            summary="Caller facing eviction and needs immediate legal assistance",
            resolution="",
            escalated=True,
            crm_logged=True,
            timestamp=(now - timedelta(hours=4)).isoformat(),
        ),
    ]


class SQLiteCallStoreAdapter(CallStoreAdapter):
    """SQLite-backed call store for development and demo."""

    def __init__(self, db_path: str | Path = "data/call_store.db") -> None:
        self.db_path = str(db_path)
        self._initialized = False

    async def _ensure_init(self) -> None:
        if self._initialized:
            return
        async with aiosqlite.connect(self.db_path) as db:
            await db.executescript(CREATE_TABLES)
            cursor = await db.execute("SELECT COUNT(*) FROM call_summaries")
            row = await cursor.fetchone()
            if row[0] == 0:
                await self._seed_demo_data(db)
            await db.commit()
        self._initialized = True
        logger.info("Call store initialized (db=%s)", self.db_path)

    async def _seed_demo_data(self, db: aiosqlite.Connection) -> None:
        for c in _generate_demo_calls():
            await db.execute(
                "INSERT INTO call_summaries (call_id, phone, intent, triage_priority, summary, resolution, escalated, crm_logged, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (c.call_id, c.phone, c.intent, c.triage_priority, c.summary, c.resolution, int(c.escalated), int(c.crm_logged), c.timestamp),
            )
        logger.info("Seeded %d demo calls", len(_generate_demo_calls()))

    async def save_call(self, call: CallSummary) -> CallSummary:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute(
                "INSERT OR REPLACE INTO call_summaries (call_id, phone, intent, triage_priority, summary, resolution, escalated, crm_logged, timestamp) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (call.call_id, call.phone, call.intent, call.triage_priority, call.summary, call.resolution, int(call.escalated), int(call.crm_logged), call.timestamp),
            )
            await db.commit()
        return call

    async def get_calls(
        self, date: str = "", limit: int = 50
    ) -> list[CallSummary]:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if date:
                cursor = await db.execute(
                    "SELECT * FROM call_summaries WHERE timestamp LIKE ? ORDER BY timestamp DESC LIMIT ?",
                    (f"{date}%", limit),
                )
            else:
                cursor = await db.execute(
                    "SELECT * FROM call_summaries ORDER BY timestamp DESC LIMIT ?",
                    (limit,),
                )
            rows = await cursor.fetchall()
            return [_row_to_call(r) for r in rows]

    async def get_escalated_calls(self, date: str = "") -> list[CallSummary]:
        await self._ensure_init()
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            if date:
                cursor = await db.execute(
                    "SELECT * FROM call_summaries WHERE escalated = 1 AND timestamp LIKE ? ORDER BY timestamp DESC",
                    (f"{date}%",),
                )
            else:
                cursor = await db.execute(
                    "SELECT * FROM call_summaries WHERE escalated = 1 ORDER BY timestamp DESC"
                )
            rows = await cursor.fetchall()
            return [_row_to_call(r) for r in rows]

    async def close(self) -> None:
        pass


def _row_to_call(row) -> CallSummary:
    return CallSummary(
        call_id=row["call_id"],
        phone=row["phone"] or "",
        intent=row["intent"] or "",
        triage_priority=row["triage_priority"] or "normal",
        summary=row["summary"] or "",
        resolution=row["resolution"] or "",
        escalated=bool(row["escalated"]),
        crm_logged=bool(row["crm_logged"]),
        timestamp=row["timestamp"] or "",
    )
