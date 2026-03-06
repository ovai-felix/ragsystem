"""Suite runner — executes all eval sets in a suite as benchmarks."""

import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone

from rag.config import settings
from rag.eval.eval_service import run_benchmark
from rag.eval.log_service import append_log

logger = logging.getLogger(__name__)


def _db():
    conn = sqlite3.connect(str(settings.sqlite_db_path))
    conn.row_factory = sqlite3.Row
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_suite(suite_run_id: str) -> None:
    """Execute a suite run — creates and runs a benchmark for each member eval set."""
    conn = _db()
    try:
        run = dict(conn.execute(
            "SELECT * FROM eval_suite_runs WHERE id = ?", (suite_run_id,)
        ).fetchone())
    finally:
        conn.close()

    suite_id = run["suite_id"]
    config = json.loads(run["config"])

    # Get suite threshold
    conn = _db()
    try:
        suite = dict(conn.execute("SELECT * FROM eval_suites WHERE id = ?", (suite_id,)).fetchone())
        threshold = suite["threshold"]
    finally:
        conn.close()

    # Update to running
    conn = _db()
    try:
        conn.execute(
            "UPDATE eval_suite_runs SET status = 'running', started_at = ? WHERE id = ?",
            (_now(), suite_run_id),
        )
        conn.commit()
    finally:
        conn.close()

    append_log(suite_run_id, "suite", f"Starting suite run for '{suite['name']}'")

    # Get member eval sets
    conn = _db()
    try:
        members = conn.execute(
            "SELECT eval_set_id FROM eval_suite_members WHERE suite_id = ?", (suite_id,)
        ).fetchall()
    finally:
        conn.close()

    passed_count = 0
    failed_count = 0

    for i, member in enumerate(members):
        eval_set_id = member["eval_set_id"]
        bid = str(uuid.uuid4())

        append_log(suite_run_id, "suite", f"[{i+1}/{len(members)}] Running benchmark for eval set {eval_set_id}")

        # Create benchmark
        conn = _db()
        try:
            count = conn.execute(
                "SELECT COUNT(*) FROM eval_golden_answers WHERE eval_set_id = ?",
                (eval_set_id,),
            ).fetchone()[0]
            conn.execute(
                """INSERT INTO eval_benchmarks
                   (id, eval_set_id, name, config, status, total_queries, threshold, created_at)
                   VALUES (?, ?, ?, ?, 'pending', ?, ?, ?)""",
                (bid, eval_set_id, f"Suite: {suite['name']}", json.dumps(config), count, threshold, _now()),
            )
            conn.commit()
        finally:
            conn.close()

        # Run benchmark synchronously within suite
        try:
            run_benchmark(bid)

            conn = _db()
            try:
                bench = dict(conn.execute(
                    "SELECT status, passed FROM eval_benchmarks WHERE id = ?", (bid,)
                ).fetchone())
            finally:
                conn.close()

            if bench["status"] == "completed" and bench["passed"]:
                passed_count += 1
                append_log(suite_run_id, "suite", f"  -> PASSED")
            else:
                failed_count += 1
                append_log(suite_run_id, "suite", f"  -> FAILED")

        except Exception as e:
            failed_count += 1
            append_log(suite_run_id, "suite", f"  -> ERROR: {e}", level="ERROR")

        # Update progress
        conn = _db()
        try:
            conn.execute(
                """UPDATE eval_suite_runs SET
                   completed_evals = ?, passed_evals = ?, failed_evals = ?
                   WHERE id = ?""",
                (i + 1, passed_count, failed_count, suite_run_id),
            )
            conn.commit()
        finally:
            conn.close()

    # Finalize
    overall_passed = failed_count == 0
    conn = _db()
    try:
        conn.execute(
            """UPDATE eval_suite_runs SET
               status = 'completed', overall_passed = ?, completed_at = ?
               WHERE id = ?""",
            (int(overall_passed), _now(), suite_run_id),
        )
        conn.commit()
    finally:
        conn.close()

    append_log(
        suite_run_id, "suite",
        f"Suite complete: {passed_count} passed, {failed_count} failed, overall={'PASS' if overall_passed else 'FAIL'}"
    )
