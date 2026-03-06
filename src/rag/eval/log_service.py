"""Run log management for benchmark/experiment/suite executions."""

import sqlite3
from datetime import datetime, timezone

from rag.config import settings


def append_log(
    run_id: str,
    run_type: str,
    message: str,
    level: str = "INFO",
    seq: int | None = None,
) -> None:
    conn = sqlite3.connect(str(settings.sqlite_db_path))
    try:
        if seq is None:
            row = conn.execute(
                "SELECT COALESCE(MAX(seq), 0) FROM eval_run_logs WHERE run_id = ?",
                (run_id,),
            ).fetchone()
            seq = row[0] + 1
        conn.execute(
            """INSERT INTO eval_run_logs (run_id, run_type, seq, timestamp, level, message)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (run_id, run_type, seq, datetime.now(timezone.utc).isoformat(), level, message),
        )
        conn.commit()
    finally:
        conn.close()


def get_logs(run_id: str, after_seq: int = 0) -> list[dict]:
    conn = sqlite3.connect(str(settings.sqlite_db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT seq, timestamp, level, message FROM eval_run_logs WHERE run_id = ? AND seq > ? ORDER BY seq",
            (run_id, after_seq),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
