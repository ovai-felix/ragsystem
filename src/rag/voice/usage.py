"""SQLite-based voice usage tracking."""

import sqlite3
from datetime import datetime, timezone

from rag.config import settings


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(str(settings.voice_usage_db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS voice_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            endpoint TEXT NOT NULL,
            provider TEXT NOT NULL,
            characters INTEGER DEFAULT 0,
            audio_seconds REAL DEFAULT 0.0,
            estimated_cost REAL DEFAULT 0.0,
            timestamp TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_voice_usage_user
        ON voice_usage (username, timestamp)
    """)
    conn.commit()
    return conn


def record_usage(
    username: str,
    endpoint: str,
    provider: str,
    characters: int = 0,
    audio_seconds: float = 0.0,
    estimated_cost: float = 0.0,
) -> None:
    conn = _get_conn()
    try:
        conn.execute(
            """INSERT INTO voice_usage
               (username, endpoint, provider, characters, audio_seconds, estimated_cost, timestamp)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                username,
                endpoint,
                provider,
                characters,
                audio_seconds,
                estimated_cost,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def get_usage_summary(username: str) -> dict:
    conn = _get_conn()
    try:
        row = conn.execute(
            """SELECT
                COUNT(*) as total_requests,
                COALESCE(SUM(characters), 0) as total_characters,
                COALESCE(SUM(audio_seconds), 0.0) as total_audio_seconds,
                COALESCE(SUM(estimated_cost), 0.0) as total_estimated_cost
               FROM voice_usage WHERE username = ?""",
            (username,),
        ).fetchone()

        records = conn.execute(
            """SELECT username, endpoint, provider, characters, audio_seconds,
                      estimated_cost, timestamp
               FROM voice_usage WHERE username = ?
               ORDER BY timestamp DESC LIMIT 50""",
            (username,),
        ).fetchall()

        return {
            "username": username,
            "total_requests": row["total_requests"],
            "total_characters": row["total_characters"],
            "total_audio_seconds": row["total_audio_seconds"],
            "total_estimated_cost": row["total_estimated_cost"],
            "records": [dict(r) for r in records],
        }
    finally:
        conn.close()
