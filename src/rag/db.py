import json
import logging
import sqlite3
import uuid
from contextlib import contextmanager

import bcrypt

from rag.config import settings

logger = logging.getLogger(__name__)

DEFAULT_USERNAME = "admin"
DEFAULT_PASSWORD = "admin"


def init_db() -> None:
    path = settings.sqlite_db_path
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            hashed_password TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    # Seed default admin user if no users exist
    row = conn.execute("SELECT COUNT(*) FROM users").fetchone()
    if row[0] == 0:
        hashed = bcrypt.hashpw(DEFAULT_PASSWORD.encode(), bcrypt.gensalt()).decode()
        conn.execute(
            "INSERT INTO users (username, hashed_password) VALUES (?, ?)",
            (DEFAULT_USERNAME, hashed),
        )
        conn.commit()

    # Initialize eval tables
    _init_eval_tables(conn)

    conn.close()


def _init_eval_tables(conn: sqlite3.Connection) -> None:
    """Create all evaluation system tables and seed built-in scorers."""
    from rag.eval.models import BUILTIN_SCORERS, EVAL_TABLES_SQL

    for sql in EVAL_TABLES_SQL:
        conn.execute(sql)
    conn.commit()

    # Add new columns to existing tables (safe ALTER for migrations)
    _safe_add_columns(conn)

    # Seed built-in scorer definitions (INSERT OR IGNORE handles duplicates)
    existing = conn.execute("SELECT COUNT(*) FROM eval_definitions WHERE is_builtin = 1").fetchone()[0]
    if existing < len(BUILTIN_SCORERS):
        for scorer in BUILTIN_SCORERS:
            conn.execute(
                """INSERT OR IGNORE INTO eval_definitions (id, name, description, scorer_type, scorer_config, threshold, is_builtin)
                   VALUES (?, ?, ?, ?, ?, ?, 1)""",
                (
                    str(uuid.uuid4()),
                    scorer["name"],
                    scorer["description"],
                    scorer["scorer_type"],
                    json.dumps({}),
                    scorer["threshold"],
                ),
            )
        conn.commit()
        new_count = conn.execute("SELECT COUNT(*) FROM eval_definitions WHERE is_builtin = 1").fetchone()[0]
        logger.info("Seeded built-in eval scorer definitions (total: %d)", new_count)

    # Seed agent eval sets and golden answers
    _seed_agent_evals(conn)


def _safe_add_columns(conn: sqlite3.Connection) -> None:
    """Add new columns to existing tables if they don't exist (migration-safe)."""
    migrations = [
        ("eval_benchmarks", "agent_metrics", "TEXT DEFAULT '{}'"),
        ("eval_benchmarks", "is_agent", "INTEGER DEFAULT 0"),
        ("eval_benchmark_results", "agent_metrics", "TEXT DEFAULT '{}'"),
        ("eval_benchmark_results", "tool_calls_made", "TEXT DEFAULT '[]'"),
        ("eval_benchmark_results", "agent_latency_ms", "REAL DEFAULT 0"),
        ("eval_benchmark_results", "is_agent", "INTEGER DEFAULT 0"),
        ("eval_benchmark_results", "turn_count", "INTEGER DEFAULT 0"),
    ]
    for table, column, col_type in migrations:
        try:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
            conn.commit()
        except sqlite3.OperationalError:
            pass  # Column already exists


def _seed_agent_evals(conn: sqlite3.Connection) -> None:
    """Seed agent-specific eval sets, golden answers, and suites."""
    from rag.eval.seed_agent_evals import AGENT_EVAL_SETS, AGENT_GOLDEN_ANSWERS, AGENT_SUITES

    # Check if agent eval sets already exist
    existing = conn.execute(
        "SELECT COUNT(*) FROM eval_sets WHERE name LIKE 'Agent -%'"
    ).fetchone()[0]

    if existing > 0:
        # Check if tool names need updating (v2: crm_search_contacts -> crm_read, etc.)
        stale = conn.execute(
            "SELECT COUNT(*) FROM eval_golden_answers ga JOIN eval_sets es ON ga.eval_set_id = es.id "
            "WHERE es.name LIKE 'Agent -%' AND ga.metadata LIKE '%crm_search_contacts%'"
        ).fetchone()[0]
        if stale == 0:
            return
        # Delete stale agent eval sets and re-seed
        agent_set_ids = [r[0] for r in conn.execute(
            "SELECT id FROM eval_sets WHERE name LIKE 'Agent -%'"
        ).fetchall()]
        for sid in agent_set_ids:
            conn.execute("DELETE FROM eval_golden_answers WHERE eval_set_id = ?", (sid,))
            conn.execute("DELETE FROM eval_suite_members WHERE eval_set_id = ?", (sid,))
            conn.execute("DELETE FROM eval_sets WHERE id = ?", (sid,))
        # Also delete stale agent suites
        conn.execute("DELETE FROM eval_suites WHERE name LIKE 'Agent -%'")
        conn.commit()
        logger.info("Deleted stale agent eval sets — re-seeding with corrected tool names")

    eval_set_ids: dict[str, str] = {}

    for es in AGENT_EVAL_SETS:
        set_id = str(uuid.uuid4())
        answers = AGENT_GOLDEN_ANSWERS.get(es["name"], [])
        conn.execute(
            "INSERT INTO eval_sets (id, name, description, query_count) VALUES (?, ?, ?, ?)",
            (set_id, es["name"], es["description"], len(answers)),
        )
        eval_set_ids[es["name"]] = set_id

        for ga in answers:
            conn.execute(
                """INSERT INTO eval_golden_answers
                   (id, eval_set_id, query, expected_output, difficulty, category, metadata)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    str(uuid.uuid4()),
                    set_id,
                    ga["query"],
                    ga["expected_output"],
                    ga["difficulty"],
                    ga["category"],
                    json.dumps(ga.get("metadata", {})),
                ),
            )

    conn.commit()

    # Seed agent suites
    for suite in AGENT_SUITES:
        suite_id = str(uuid.uuid4())
        conn.execute(
            "INSERT OR IGNORE INTO eval_suites (id, name, description, threshold) VALUES (?, ?, ?, ?)",
            (suite_id, suite["name"], suite["description"], suite["threshold"]),
        )
        for set_name in suite["eval_set_names"]:
            if set_name in eval_set_ids:
                conn.execute(
                    "INSERT OR IGNORE INTO eval_suite_members (suite_id, eval_set_id) VALUES (?, ?)",
                    (suite_id, eval_set_ids[set_name]),
                )

    conn.commit()
    total_ga = sum(len(v) for v in AGENT_GOLDEN_ANSWERS.values())
    logger.info(
        "Seeded %d agent eval sets with %d golden answers and %d suites",
        len(AGENT_EVAL_SETS), total_ga, len(AGENT_SUITES),
    )


@contextmanager
def get_db():
    conn = sqlite3.connect(str(settings.sqlite_db_path))
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()
