"""Persistent query log — records chat and agent queries for eval seeding."""

import logging
import sqlite3
import uuid
from datetime import datetime, timezone

from rag.config import settings

logger = logging.getLogger(__name__)


def _db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(settings.sqlite_db_path))
    conn.row_factory = sqlite3.Row
    return conn


async def log_query_async(
    query: str,
    answer: str = "",
    use_case: str = "chat",
    vertical: str = "",
    session_id: str = "",
    agent_id: str = "",
    username: str = "",
    latency_ms: float = 0,
) -> None:
    """Log a query to the persistent query_log table. Fire-and-forget."""
    try:
        conn = _db()
        conn.execute(
            """INSERT INTO query_log
               (id, query, answer, use_case, vertical, session_id, agent_id, username, latency_ms, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                str(uuid.uuid4()),
                query,
                answer[:10000] if answer else "",
                use_case,
                vertical,
                session_id,
                agent_id,
                username,
                latency_ms,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
        conn.close()
    except Exception as e:
        logger.warning("Failed to log query: %s", e)
