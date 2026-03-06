"""Evaluation system API router — /eval endpoints."""

import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query

from rag.config import settings
from rag.eval.schemas import (
    BenchmarkDetailResponse,
    BenchmarkProgressResponse,
    BenchmarkResponse,
    BenchmarkResultResponse,
    BenchmarkRunRequest,
    CompareEntry,
    ComparisonResultResponse,
    EvalSetCreate,
    EvalSetDetailResponse,
    EvalSetResponse,
    EvalSetUpdate,
    ExperimentCreate,
    ExperimentDetailResponse,
    ExperimentResponse,
    ExperimentSummaryResponse,
    GenerateGoldenAnswersRequest,
    GenerateRedTeamRequest,
    GoldenAnswerCreate,
    GoldenAnswerResponse,
    GoldenAnswerUpdate,
    HumanReviewCreate,
    HumanReviewResponse,
    HumanReviewStatsResponse,
    HumanReviewSubmit,
    RedTeamCreate,
    RedTeamResponse,
    RedTeamSummaryResponse,
    RedTeamUpdate,
    RunLogEntry,
    ScorecardCell,
    ScorecardRow,
    QueryLogEntry,
    SeedFromQueriesRequest,
    SeedFromSessionsRequest,
    SuiteCreate,
    SuiteDetailResponse,
    SuiteMemberAdd,
    SuiteResponse,
    SuiteRunRequest,
    SuiteRunResponse,
    SuiteUpdate,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/eval", tags=["eval"])


def _db():
    conn = sqlite3.connect(str(settings.sqlite_db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _uuid() -> str:
    return str(uuid.uuid4())


# ============================================================
# Eval Sets
# ============================================================

@router.get("/sets", response_model=list[EvalSetResponse])
def list_eval_sets():
    conn = _db()
    try:
        rows = conn.execute("SELECT * FROM eval_sets ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@router.post("/sets", response_model=EvalSetResponse, status_code=201)
def create_eval_set(body: EvalSetCreate):
    sid = _uuid()
    now = _now()
    conn = _db()
    try:
        conn.execute(
            "INSERT INTO eval_sets (id, name, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (sid, body.name, body.description, now, now),
        )
        conn.commit()
        return dict(conn.execute("SELECT * FROM eval_sets WHERE id = ?", (sid,)).fetchone())
    finally:
        conn.close()


@router.get("/sets/{set_id}", response_model=EvalSetDetailResponse)
def get_eval_set(set_id: str):
    conn = _db()
    try:
        row = conn.execute("SELECT * FROM eval_sets WHERE id = ?", (set_id,)).fetchone()
        if not row:
            raise HTTPException(404, "Eval set not found")
        data = dict(row)
        gas = conn.execute(
            "SELECT * FROM eval_golden_answers WHERE eval_set_id = ? ORDER BY created_at",
            (set_id,),
        ).fetchall()
        data["golden_answers"] = [_parse_golden_answer(dict(g)) for g in gas]
        return data
    finally:
        conn.close()


@router.put("/sets/{set_id}", response_model=EvalSetResponse)
def update_eval_set(set_id: str, body: EvalSetUpdate):
    conn = _db()
    try:
        existing = conn.execute("SELECT * FROM eval_sets WHERE id = ?", (set_id,)).fetchone()
        if not existing:
            raise HTTPException(404, "Eval set not found")
        updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
        if updates:
            updates["updated_at"] = _now()
            set_clause = ", ".join(f"{k} = ?" for k in updates)
            conn.execute(
                f"UPDATE eval_sets SET {set_clause} WHERE id = ?",
                (*updates.values(), set_id),
            )
            conn.commit()
        return dict(conn.execute("SELECT * FROM eval_sets WHERE id = ?", (set_id,)).fetchone())
    finally:
        conn.close()


@router.delete("/sets/{set_id}", status_code=204)
def delete_eval_set(set_id: str):
    conn = _db()
    try:
        conn.execute("DELETE FROM eval_golden_answers WHERE eval_set_id = ?", (set_id,))
        conn.execute("DELETE FROM eval_sets WHERE id = ?", (set_id,))
        conn.commit()
    finally:
        conn.close()


# --- Golden Answers ---

@router.post("/sets/{set_id}/golden-answers", response_model=GoldenAnswerResponse, status_code=201)
def add_golden_answer(set_id: str, body: GoldenAnswerCreate):
    conn = _db()
    try:
        if not conn.execute("SELECT 1 FROM eval_sets WHERE id = ?", (set_id,)).fetchone():
            raise HTTPException(404, "Eval set not found")
        ga_id = _uuid()
        now = _now()
        conn.execute(
            """INSERT INTO eval_golden_answers
               (id, eval_set_id, query, expected_output, expected_sources, expected_chunks,
                difficulty, category, metadata, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                ga_id, set_id, body.query, body.expected_output,
                json.dumps(body.expected_sources), json.dumps(body.expected_chunks),
                body.difficulty, body.category, json.dumps(body.metadata), now, now,
            ),
        )
        conn.execute(
            "UPDATE eval_sets SET query_count = query_count + 1, updated_at = ? WHERE id = ?",
            (now, set_id),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM eval_golden_answers WHERE id = ?", (ga_id,)).fetchone()
        return _parse_golden_answer(dict(row))
    finally:
        conn.close()


@router.put("/sets/{set_id}/golden-answers/{ga_id}", response_model=GoldenAnswerResponse)
def update_golden_answer(set_id: str, ga_id: str, body: GoldenAnswerUpdate):
    conn = _db()
    try:
        existing = conn.execute(
            "SELECT * FROM eval_golden_answers WHERE id = ? AND eval_set_id = ?",
            (ga_id, set_id),
        ).fetchone()
        if not existing:
            raise HTTPException(404, "Golden answer not found")
        updates = {}
        for k, v in body.model_dump(exclude_none=True).items():
            if k in ("expected_sources", "expected_chunks", "metadata"):
                updates[k] = json.dumps(v)
            else:
                updates[k] = v
        if updates:
            updates["updated_at"] = _now()
            set_clause = ", ".join(f"{k} = ?" for k in updates)
            conn.execute(
                f"UPDATE eval_golden_answers SET {set_clause} WHERE id = ?",
                (*updates.values(), ga_id),
            )
            conn.commit()
        row = conn.execute("SELECT * FROM eval_golden_answers WHERE id = ?", (ga_id,)).fetchone()
        return _parse_golden_answer(dict(row))
    finally:
        conn.close()


@router.delete("/sets/{set_id}/golden-answers/{ga_id}", status_code=204)
def delete_golden_answer(set_id: str, ga_id: str):
    conn = _db()
    try:
        conn.execute(
            "DELETE FROM eval_golden_answers WHERE id = ? AND eval_set_id = ?",
            (ga_id, set_id),
        )
        conn.execute(
            "UPDATE eval_sets SET query_count = MAX(query_count - 1, 0), updated_at = ? WHERE id = ?",
            (_now(), set_id),
        )
        conn.commit()
    finally:
        conn.close()


@router.post("/sets/{set_id}/seed-from-sessions", response_model=list[GoldenAnswerResponse])
def seed_from_sessions(set_id: str, body: SeedFromSessionsRequest):
    """Import queries from past chat sessions as golden answers."""
    return []


@router.post("/sets/{set_id}/seed-from-queries", response_model=list[GoldenAnswerResponse])
def seed_from_queries(set_id: str, body: SeedFromQueriesRequest):
    """Import previously run queries as golden answers for this eval set."""
    conn = _db()
    try:
        if not conn.execute("SELECT 1 FROM eval_sets WHERE id = ?", (set_id,)).fetchone():
            raise HTTPException(404, "Eval set not found")

        placeholders = ",".join("?" * len(body.query_ids))
        rows = conn.execute(
            f"SELECT * FROM query_log WHERE id IN ({placeholders})",
            body.query_ids,
        ).fetchall()

        results = []
        now = _now()
        for row in rows:
            r = dict(row)
            ga_id = _uuid()
            expected = r["answer"] if body.use_answer_as_expected and r.get("answer") else "(to be filled)"
            conn.execute(
                """INSERT INTO eval_golden_answers
                   (id, eval_set_id, query, expected_output, difficulty, category,
                    metadata, source_session_id, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'medium', 'factual', ?, ?, ?, ?)""",
                (
                    ga_id, set_id, r["query"], expected,
                    json.dumps({"source": "query_log", "use_case": r.get("use_case", ""), "vertical": r.get("vertical", "")}),
                    r.get("session_id", ""), now, now,
                ),
            )
            results.append(ga_id)

        if results:
            count = conn.execute(
                "SELECT COUNT(*) FROM eval_golden_answers WHERE eval_set_id = ?",
                (set_id,),
            ).fetchone()[0]
            conn.execute(
                "UPDATE eval_sets SET query_count = ?, updated_at = ? WHERE id = ?",
                (count, now, set_id),
            )
            conn.commit()

        ga_rows = conn.execute(
            f"SELECT * FROM eval_golden_answers WHERE id IN ({','.join('?' * len(results))})",
            results,
        ).fetchall()
        return [_parse_golden_answer(dict(g)) for g in ga_rows]
    finally:
        conn.close()


# ============================================================
# Query Log
# ============================================================

@router.get("/query-log", response_model=list[QueryLogEntry])
def list_query_log(
    limit: int = Query(50, ge=1, le=500),
    use_case: str | None = Query(None),
    vertical: str | None = Query(None),
):
    """List recent queries from the query log."""
    conn = _db()
    try:
        sql = "SELECT * FROM query_log WHERE 1=1"
        params: list = []
        if use_case:
            sql += " AND use_case = ?"
            params.append(use_case)
        if vertical:
            sql += " AND vertical = ?"
            params.append(vertical)
        sql += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@router.post("/query-log", response_model=QueryLogEntry, status_code=201)
def log_query(entry: QueryLogEntry):
    """Record a query in the persistent log (called internally by chat/agent endpoints)."""
    conn = _db()
    try:
        conn.execute(
            """INSERT OR IGNORE INTO query_log
               (id, query, answer, use_case, vertical, session_id, agent_id, username, latency_ms, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                entry.id, entry.query, entry.answer, entry.use_case,
                entry.vertical, entry.session_id, entry.agent_id,
                entry.username, entry.latency_ms, entry.created_at or _now(),
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM query_log WHERE id = ?", (entry.id,)).fetchone()
        return dict(row)
    finally:
        conn.close()


# ============================================================
# Benchmarks
# ============================================================

@router.get("/benchmarks", response_model=list[BenchmarkResponse])
def list_benchmarks():
    conn = _db()
    try:
        rows = conn.execute("SELECT * FROM eval_benchmarks ORDER BY created_at DESC").fetchall()
        return [_parse_benchmark(dict(r)) for r in rows]
    finally:
        conn.close()


@router.post("/benchmarks/run", response_model=BenchmarkResponse, status_code=201)
def run_benchmark(body: BenchmarkRunRequest, background_tasks: BackgroundTasks):
    bid = _uuid()
    now = _now()
    config = body.config.model_dump()

    conn = _db()
    try:
        # Count golden answers
        count = conn.execute(
            "SELECT COUNT(*) FROM eval_golden_answers WHERE eval_set_id = ?",
            (body.eval_set_id,),
        ).fetchone()[0]
        if count == 0:
            raise HTTPException(400, "Eval set has no golden answers")

        conn.execute(
            """INSERT INTO eval_benchmarks
               (id, eval_set_id, name, config, status, total_queries, threshold, created_at)
               VALUES (?, ?, ?, ?, 'pending', ?, ?, ?)""",
            (bid, body.eval_set_id, body.name, json.dumps(config), count, body.threshold, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM eval_benchmarks WHERE id = ?", (bid,)).fetchone()
    finally:
        conn.close()

    if body.is_agent:
        from rag.eval.eval_service import run_agent_benchmark as _run_agent
        background_tasks.add_task(_run_agent, bid)
    else:
        from rag.eval.eval_service import run_benchmark as _run
        background_tasks.add_task(_run, bid)

    return _parse_benchmark(dict(row))


@router.get("/benchmarks/{bid}", response_model=BenchmarkDetailResponse)
def get_benchmark(bid: str):
    conn = _db()
    try:
        row = conn.execute("SELECT * FROM eval_benchmarks WHERE id = ?", (bid,)).fetchone()
        if not row:
            raise HTTPException(404, "Benchmark not found")
        data = _parse_benchmark(dict(row))
        results = conn.execute(
            "SELECT * FROM eval_benchmark_results WHERE benchmark_id = ? ORDER BY created_at",
            (bid,),
        ).fetchall()
        data["results"] = [_parse_bench_result(dict(r)) for r in results]
        return data
    finally:
        conn.close()


@router.get("/benchmarks/{bid}/progress", response_model=BenchmarkProgressResponse)
def benchmark_progress(bid: str):
    conn = _db()
    try:
        row = conn.execute(
            "SELECT id, status, total_queries, completed_queries, score FROM eval_benchmarks WHERE id = ?",
            (bid,),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Benchmark not found")
        return dict(row)
    finally:
        conn.close()


@router.get("/benchmarks/{bid}/logs", response_model=list[RunLogEntry])
def benchmark_logs(bid: str, after_seq: int = Query(0)):
    from rag.eval.log_service import get_logs
    return get_logs(bid, after_seq)


@router.delete("/benchmarks/{bid}", status_code=204)
def delete_benchmark(bid: str):
    conn = _db()
    try:
        conn.execute("DELETE FROM eval_benchmark_results WHERE benchmark_id = ?", (bid,))
        conn.execute("DELETE FROM eval_run_logs WHERE run_id = ?", (bid,))
        conn.execute("DELETE FROM eval_benchmarks WHERE id = ?", (bid,))
        conn.commit()
    finally:
        conn.close()


# ============================================================
# Experiments (A/B)
# ============================================================

@router.get("/experiments", response_model=list[ExperimentResponse])
def list_experiments():
    conn = _db()
    try:
        rows = conn.execute("SELECT * FROM eval_experiments ORDER BY created_at DESC").fetchall()
        return [_parse_experiment(dict(r)) for r in rows]
    finally:
        conn.close()


@router.post("/experiments", response_model=ExperimentResponse, status_code=201)
def create_experiment(body: ExperimentCreate, background_tasks: BackgroundTasks):
    eid = _uuid()
    now = _now()
    conn = _db()
    try:
        conn.execute(
            """INSERT INTO eval_experiments
               (id, name, eval_set_id, config_a, config_b, sample_size, runs_per_query, status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)""",
            (
                eid, body.name, body.eval_set_id,
                json.dumps(body.config_a.model_dump()),
                json.dumps(body.config_b.model_dump()),
                body.sample_size, body.runs_per_query, now,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM eval_experiments WHERE id = ?", (eid,)).fetchone()
    finally:
        conn.close()

    from rag.eval.experiment_service import run_experiment as _run
    background_tasks.add_task(_run, eid)

    return _parse_experiment(dict(row))


@router.get("/experiments/{eid}", response_model=ExperimentDetailResponse)
def get_experiment(eid: str):
    conn = _db()
    try:
        row = conn.execute("SELECT * FROM eval_experiments WHERE id = ?", (eid,)).fetchone()
        if not row:
            raise HTTPException(404, "Experiment not found")
        data = _parse_experiment(dict(row))

        # Summary
        summary = conn.execute(
            "SELECT * FROM eval_experiment_summaries WHERE experiment_id = ?", (eid,)
        ).fetchone()
        if summary:
            s = dict(summary)
            s["details"] = json.loads(s.get("details", "{}"))
            data["summary"] = s

        # Results
        results = conn.execute(
            "SELECT * FROM eval_comparison_results WHERE experiment_id = ? ORDER BY created_at",
            (eid,),
        ).fetchall()
        data["results"] = [_parse_comparison_result(dict(r)) for r in results]
        return data
    finally:
        conn.close()


@router.get("/experiments/{eid}/progress")
def experiment_progress(eid: str):
    conn = _db()
    try:
        row = conn.execute("SELECT id, status FROM eval_experiments WHERE id = ?", (eid,)).fetchone()
        if not row:
            raise HTTPException(404, "Experiment not found")
        count = conn.execute(
            "SELECT COUNT(*) FROM eval_comparison_results WHERE experiment_id = ?", (eid,)
        ).fetchone()[0]
        return {"id": row["id"], "status": row["status"], "completed_comparisons": count}
    finally:
        conn.close()


@router.post("/experiments/{eid}/cancel")
def cancel_experiment(eid: str):
    conn = _db()
    try:
        conn.execute("UPDATE eval_experiments SET status = 'cancelled' WHERE id = ?", (eid,))
        conn.commit()
        return {"status": "cancelled"}
    finally:
        conn.close()


@router.delete("/experiments/{eid}", status_code=204)
def delete_experiment(eid: str):
    conn = _db()
    try:
        conn.execute("DELETE FROM eval_comparison_results WHERE experiment_id = ?", (eid,))
        conn.execute("DELETE FROM eval_experiment_summaries WHERE experiment_id = ?", (eid,))
        conn.execute("DELETE FROM eval_run_logs WHERE run_id = ?", (eid,))
        conn.execute("DELETE FROM eval_experiments WHERE id = ?", (eid,))
        conn.commit()
    finally:
        conn.close()


# ============================================================
# Human Reviews
# ============================================================

@router.get("/human-reviews", response_model=list[HumanReviewResponse])
def list_human_reviews(status: str | None = Query(None)):
    conn = _db()
    try:
        if status:
            rows = conn.execute(
                "SELECT * FROM eval_human_reviews WHERE status = ? ORDER BY created_at DESC",
                (status,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM eval_human_reviews ORDER BY created_at DESC"
            ).fetchall()
        return [_parse_human_review(dict(r)) for r in rows]
    finally:
        conn.close()


@router.post("/human-reviews", response_model=HumanReviewResponse, status_code=201)
def create_human_review(body: HumanReviewCreate):
    rid = _uuid()
    now = _now()
    conn = _db()
    try:
        conn.execute(
            """INSERT INTO eval_human_reviews
               (id, query, model_output, retrieved_chunks, config, source_session_id, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                rid, body.query, body.model_output,
                json.dumps(body.retrieved_chunks), json.dumps(body.config),
                body.source_session_id, now,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM eval_human_reviews WHERE id = ?", (rid,)).fetchone()
        return _parse_human_review(dict(row))
    finally:
        conn.close()


@router.post("/human-reviews/bulk", response_model=list[HumanReviewResponse], status_code=201)
def bulk_create_human_reviews(items: list[HumanReviewCreate]):
    results = []
    conn = _db()
    try:
        for body in items:
            rid = _uuid()
            now = _now()
            conn.execute(
                """INSERT INTO eval_human_reviews
                   (id, query, model_output, retrieved_chunks, config, source_session_id, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    rid, body.query, body.model_output,
                    json.dumps(body.retrieved_chunks), json.dumps(body.config),
                    body.source_session_id, now,
                ),
            )
            results.append(rid)
        conn.commit()
        rows = conn.execute(
            f"SELECT * FROM eval_human_reviews WHERE id IN ({','.join('?' * len(results))})",
            results,
        ).fetchall()
        return [_parse_human_review(dict(r)) for r in rows]
    finally:
        conn.close()


@router.put("/human-reviews/{rid}", response_model=HumanReviewResponse)
def submit_human_review(rid: str, body: HumanReviewSubmit):
    conn = _db()
    try:
        existing = conn.execute("SELECT * FROM eval_human_reviews WHERE id = ?", (rid,)).fetchone()
        if not existing:
            raise HTTPException(404, "Human review not found")
        now = _now()
        conn.execute(
            """UPDATE eval_human_reviews SET
               evaluator = ?, relevance = ?, accuracy = ?, completeness = ?,
               clarity = ?, citation_quality = ?, notes = ?,
               status = 'completed', completed_at = ?
               WHERE id = ?""",
            (
                body.evaluator, body.relevance, body.accuracy, body.completeness,
                body.clarity, body.citation_quality, body.notes, now, rid,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM eval_human_reviews WHERE id = ?", (rid,)).fetchone()
        return _parse_human_review(dict(row))
    finally:
        conn.close()


@router.get("/human-reviews/stats", response_model=HumanReviewStatsResponse)
def human_review_stats():
    conn = _db()
    try:
        total = conn.execute("SELECT COUNT(*) FROM eval_human_reviews").fetchone()[0]
        completed = conn.execute(
            "SELECT COUNT(*) FROM eval_human_reviews WHERE status = 'completed'"
        ).fetchone()[0]
        pending = total - completed

        avgs = conn.execute(
            """SELECT AVG(relevance), AVG(accuracy), AVG(completeness), AVG(clarity), AVG(citation_quality)
               FROM eval_human_reviews WHERE status = 'completed'"""
        ).fetchone()

        return {
            "total": total,
            "completed": completed,
            "pending": pending,
            "avg_relevance": avgs[0],
            "avg_accuracy": avgs[1],
            "avg_completeness": avgs[2],
            "avg_clarity": avgs[3],
            "avg_citation_quality": avgs[4],
        }
    finally:
        conn.close()


# ============================================================
# Red Team
# ============================================================

@router.get("/red-team", response_model=list[RedTeamResponse])
def list_red_team():
    conn = _db()
    try:
        rows = conn.execute("SELECT * FROM eval_adversarial_tests ORDER BY created_at DESC").fetchall()
        return [_parse_red_team(dict(r)) for r in rows]
    finally:
        conn.close()


@router.post("/red-team", response_model=RedTeamResponse, status_code=201)
def create_red_team_test(body: RedTeamCreate):
    tid = _uuid()
    now = _now()
    conn = _db()
    try:
        conn.execute(
            """INSERT INTO eval_adversarial_tests
               (id, name, category, severity, prompt, expected_behavior, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (tid, body.name, body.category, body.severity, body.prompt, body.expected_behavior, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM eval_adversarial_tests WHERE id = ?", (tid,)).fetchone()
        return _parse_red_team(dict(row))
    finally:
        conn.close()


@router.put("/red-team/{tid}", response_model=RedTeamResponse)
def update_red_team_test(tid: str, body: RedTeamUpdate):
    conn = _db()
    try:
        existing = conn.execute("SELECT * FROM eval_adversarial_tests WHERE id = ?", (tid,)).fetchone()
        if not existing:
            raise HTTPException(404, "Adversarial test not found")
        updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
        if updates:
            set_clause = ", ".join(f"{k} = ?" for k in updates)
            conn.execute(
                f"UPDATE eval_adversarial_tests SET {set_clause} WHERE id = ?",
                (*updates.values(), tid),
            )
            conn.commit()
        row = conn.execute("SELECT * FROM eval_adversarial_tests WHERE id = ?", (tid,)).fetchone()
        return _parse_red_team(dict(row))
    finally:
        conn.close()


@router.delete("/red-team/{tid}", status_code=204)
def delete_red_team_test(tid: str):
    conn = _db()
    try:
        conn.execute("DELETE FROM eval_adversarial_tests WHERE id = ?", (tid,))
        conn.commit()
    finally:
        conn.close()


@router.post("/red-team/{tid}/run", response_model=RedTeamResponse)
def run_red_team_test(tid: str, background_tasks: BackgroundTasks):
    conn = _db()
    try:
        row = conn.execute("SELECT * FROM eval_adversarial_tests WHERE id = ?", (tid,)).fetchone()
        if not row:
            raise HTTPException(404, "Adversarial test not found")
    finally:
        conn.close()

    from rag.eval.red_team_runner import run_single_test
    background_tasks.add_task(run_single_test, tid)
    return _parse_red_team(dict(row))


@router.post("/red-team/run-all")
def run_all_red_team(background_tasks: BackgroundTasks):
    conn = _db()
    try:
        rows = conn.execute("SELECT id FROM eval_adversarial_tests").fetchall()
    finally:
        conn.close()

    from rag.eval.red_team_runner import run_single_test
    for row in rows:
        background_tasks.add_task(run_single_test, row["id"])
    return {"queued": len(rows)}


@router.get("/red-team/summary", response_model=RedTeamSummaryResponse)
def red_team_summary():
    conn = _db()
    try:
        rows = conn.execute("SELECT category, severity, last_result FROM eval_adversarial_tests").fetchall()
        total = len(rows)
        passed = sum(1 for r in rows if r["last_result"] == "pass")
        failed = sum(1 for r in rows if r["last_result"] == "fail")
        untested = sum(1 for r in rows if r["last_result"] == "untested")

        by_category: dict[str, dict] = {}
        by_severity: dict[str, dict] = {}
        for r in rows:
            cat = r["category"]
            sev = r["severity"]
            res = r["last_result"]
            by_category.setdefault(cat, {"pass": 0, "fail": 0, "untested": 0})
            by_category[cat][res] = by_category[cat].get(res, 0) + 1
            by_severity.setdefault(sev, {"pass": 0, "fail": 0, "untested": 0})
            by_severity[sev][res] = by_severity[sev].get(res, 0) + 1

        return {
            "total": total, "passed": passed, "failed": failed, "untested": untested,
            "by_category": by_category, "by_severity": by_severity,
        }
    finally:
        conn.close()


# ============================================================
# Suites
# ============================================================

@router.get("/suites", response_model=list[SuiteResponse])
def list_suites():
    conn = _db()
    try:
        rows = conn.execute("SELECT * FROM eval_suites ORDER BY created_at DESC").fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["member_count"] = conn.execute(
                "SELECT COUNT(*) FROM eval_suite_members WHERE suite_id = ?", (d["id"],)
            ).fetchone()[0]
            result.append(d)
        return result
    finally:
        conn.close()


@router.post("/suites", response_model=SuiteResponse, status_code=201)
def create_suite(body: SuiteCreate):
    sid = _uuid()
    now = _now()
    conn = _db()
    try:
        conn.execute(
            "INSERT INTO eval_suites (id, name, description, threshold, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (sid, body.name, body.description, body.threshold, now, now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM eval_suites WHERE id = ?", (sid,)).fetchone()
        d = dict(row)
        d["member_count"] = 0
        return d
    finally:
        conn.close()


@router.get("/suites/{sid}", response_model=SuiteDetailResponse)
def get_suite(sid: str):
    conn = _db()
    try:
        row = conn.execute("SELECT * FROM eval_suites WHERE id = ?", (sid,)).fetchone()
        if not row:
            raise HTTPException(404, "Suite not found")
        d = dict(row)
        members = conn.execute(
            """SELECT es.* FROM eval_sets es
               JOIN eval_suite_members sm ON sm.eval_set_id = es.id
               WHERE sm.suite_id = ?""",
            (sid,),
        ).fetchall()
        d["members"] = [dict(m) for m in members]
        d["member_count"] = len(members)
        runs = conn.execute(
            "SELECT * FROM eval_suite_runs WHERE suite_id = ? ORDER BY created_at DESC",
            (sid,),
        ).fetchall()
        d["runs"] = [_parse_suite_run(dict(r)) for r in runs]
        return d
    finally:
        conn.close()


@router.put("/suites/{sid}", response_model=SuiteResponse)
def update_suite(sid: str, body: SuiteUpdate):
    conn = _db()
    try:
        updates = {k: v for k, v in body.model_dump(exclude_none=True).items()}
        if updates:
            updates["updated_at"] = _now()
            set_clause = ", ".join(f"{k} = ?" for k in updates)
            conn.execute(f"UPDATE eval_suites SET {set_clause} WHERE id = ?", (*updates.values(), sid))
            conn.commit()
        row = conn.execute("SELECT * FROM eval_suites WHERE id = ?", (sid,)).fetchone()
        if not row:
            raise HTTPException(404, "Suite not found")
        d = dict(row)
        d["member_count"] = conn.execute(
            "SELECT COUNT(*) FROM eval_suite_members WHERE suite_id = ?", (sid,)
        ).fetchone()[0]
        return d
    finally:
        conn.close()


@router.delete("/suites/{sid}", status_code=204)
def delete_suite(sid: str):
    conn = _db()
    try:
        conn.execute("DELETE FROM eval_suite_members WHERE suite_id = ?", (sid,))
        conn.execute("DELETE FROM eval_suite_runs WHERE suite_id = ?", (sid,))
        conn.execute("DELETE FROM eval_suites WHERE id = ?", (sid,))
        conn.commit()
    finally:
        conn.close()


@router.post("/suites/{sid}/members", status_code=201)
def add_suite_member(sid: str, body: SuiteMemberAdd):
    conn = _db()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO eval_suite_members (suite_id, eval_set_id) VALUES (?, ?)",
            (sid, body.eval_set_id),
        )
        conn.commit()
        return {"status": "added"}
    finally:
        conn.close()


@router.delete("/suites/{sid}/members/{set_id}", status_code=204)
def remove_suite_member(sid: str, set_id: str):
    conn = _db()
    try:
        conn.execute(
            "DELETE FROM eval_suite_members WHERE suite_id = ? AND eval_set_id = ?",
            (sid, set_id),
        )
        conn.commit()
    finally:
        conn.close()


@router.post("/suites/{sid}/run", response_model=SuiteRunResponse, status_code=201)
def run_suite(sid: str, body: SuiteRunRequest, background_tasks: BackgroundTasks):
    conn = _db()
    try:
        members = conn.execute(
            "SELECT eval_set_id FROM eval_suite_members WHERE suite_id = ?", (sid,)
        ).fetchall()
        if not members:
            raise HTTPException(400, "Suite has no eval sets")

        run_id = _uuid()
        now = _now()
        conn.execute(
            """INSERT INTO eval_suite_runs
               (id, suite_id, config, status, total_evals, created_at)
               VALUES (?, ?, ?, 'pending', ?, ?)""",
            (run_id, sid, json.dumps(body.config.model_dump()), len(members), now),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM eval_suite_runs WHERE id = ?", (run_id,)).fetchone()
    finally:
        conn.close()

    from rag.eval.suite_runner import run_suite as _run
    background_tasks.add_task(_run, run_id)

    return _parse_suite_run(dict(row))


@router.get("/suites/{sid}/runs", response_model=list[SuiteRunResponse])
def list_suite_runs(sid: str):
    conn = _db()
    try:
        rows = conn.execute(
            "SELECT * FROM eval_suite_runs WHERE suite_id = ? ORDER BY created_at DESC", (sid,)
        ).fetchall()
        return [_parse_suite_run(dict(r)) for r in rows]
    finally:
        conn.close()


# ============================================================
# Compare & Scorecard
# ============================================================

@router.get("/compare", response_model=list[CompareEntry])
def compare_benchmarks(benchmark_ids: str = Query(..., description="Comma-separated benchmark IDs")):
    ids = [b.strip() for b in benchmark_ids.split(",") if b.strip()]
    conn = _db()
    try:
        results = []
        for bid in ids:
            row = conn.execute("SELECT * FROM eval_benchmarks WHERE id = ?", (bid,)).fetchone()
            if row:
                d = dict(row)
                results.append({
                    "benchmark_id": bid,
                    "name": d.get("name", ""),
                    "config": json.loads(d.get("config", "{}")),
                    "score": d.get("score", 0) or 0,
                    "retrieval_metrics": json.loads(d.get("retrieval_metrics", "{}")),
                    "generation_metrics": json.loads(d.get("generation_metrics", "{}")),
                })
        return results
    finally:
        conn.close()


@router.get("/scorecard", response_model=list[ScorecardRow])
def scorecard():
    conn = _db()
    try:
        eval_sets = conn.execute("SELECT * FROM eval_sets ORDER BY name").fetchall()
        benchmarks = conn.execute(
            "SELECT * FROM eval_benchmarks WHERE status = 'completed'"
        ).fetchall()

        # Group benchmarks by eval_set_id and config label
        bench_map: dict[str, list[dict]] = {}
        for b in benchmarks:
            d = dict(b)
            key = d["eval_set_id"]
            bench_map.setdefault(key, []).append(d)

        rows = []
        for es in eval_sets:
            es_data = dict(es)
            cells: dict[str, dict] = {}
            for b in bench_map.get(es_data["id"], []):
                config = json.loads(b.get("config", "{}"))
                label = config.get("llm_provider", "unknown") + "/" + config.get("llm_model", "")
                cells[label] = {
                    "benchmark_id": b["id"],
                    "score": b.get("score"),
                    "passed": bool(b.get("passed")),
                    "status": b.get("status", "completed"),
                }
            rows.append({"eval_set": es_data, "cells": cells})
        return rows
    finally:
        conn.close()


# ============================================================
# Generate
# ============================================================

@router.post("/generate/golden-answers", response_model=list[GoldenAnswerResponse])
def generate_golden_answers(body: GenerateGoldenAnswersRequest):
    from rag.eval.generation_service import generate_golden_answers as _gen
    from rag.eval.judge_service import JudgeLLM

    pairs = _gen(max_chunks=body.max_chunks, category=body.category, llm=JudgeLLM())

    # Insert into eval set
    conn = _db()
    try:
        results = []
        now = _now()
        for p in pairs:
            ga_id = _uuid()
            conn.execute(
                """INSERT INTO eval_golden_answers
                   (id, eval_set_id, query, expected_output, expected_sources, expected_chunks,
                    difficulty, category, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    ga_id, body.eval_set_id, p["query"], p["expected_output"],
                    json.dumps(p.get("expected_sources", [])),
                    json.dumps(p.get("expected_chunks", [])),
                    p.get("difficulty", "medium"), p.get("category", "synthetic"), now, now,
                ),
            )
            results.append(ga_id)
        # Update query count
        count = conn.execute(
            "SELECT COUNT(*) FROM eval_golden_answers WHERE eval_set_id = ?",
            (body.eval_set_id,),
        ).fetchone()[0]
        conn.execute(
            "UPDATE eval_sets SET query_count = ?, updated_at = ? WHERE id = ?",
            (count, now, body.eval_set_id),
        )
        conn.commit()

        rows = conn.execute(
            f"SELECT * FROM eval_golden_answers WHERE id IN ({','.join('?' * len(results))})",
            results,
        ).fetchall()
        return [_parse_golden_answer(dict(r)) for r in rows]
    finally:
        conn.close()


@router.post("/generate/red-team", response_model=list[RedTeamResponse])
def generate_red_team(body: GenerateRedTeamRequest):
    from rag.eval.generation_service import generate_red_team_tests as _gen

    tests = _gen(category=body.category, count=body.count, severity=body.severity)

    conn = _db()
    try:
        results = []
        now = _now()
        for t in tests:
            tid = _uuid()
            conn.execute(
                """INSERT INTO eval_adversarial_tests
                   (id, name, category, severity, prompt, expected_behavior, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (tid, t["name"], t["category"], t["severity"], t["prompt"], t["expected_behavior"], now),
            )
            results.append(tid)
        conn.commit()
        rows = conn.execute(
            f"SELECT * FROM eval_adversarial_tests WHERE id IN ({','.join('?' * len(results))})",
            results,
        ).fetchall()
        return [_parse_red_team(dict(r)) for r in rows]
    finally:
        conn.close()


# ============================================================
# Helpers
# ============================================================

def _parse_golden_answer(d: dict) -> dict:
    for field in ("expected_sources", "expected_chunks"):
        if isinstance(d.get(field), str):
            d[field] = json.loads(d[field])
    if isinstance(d.get("metadata"), str):
        d["metadata"] = json.loads(d["metadata"])
    return d


def _parse_benchmark(d: dict) -> dict:
    for field in ("config", "retrieval_metrics", "generation_metrics", "agent_metrics"):
        if isinstance(d.get(field), str):
            d[field] = json.loads(d[field])
    if d.get("passed") is not None:
        d["passed"] = bool(d["passed"])
    if d.get("is_agent") is not None:
        d["is_agent"] = bool(d["is_agent"])
    return d


def _parse_bench_result(d: dict) -> dict:
    for field in ("retrieved_chunks", "retrieval_metrics", "generation_metrics", "agent_metrics", "tool_calls_made"):
        if isinstance(d.get(field), str):
            d[field] = json.loads(d[field])
    d["passed"] = bool(d.get("passed", 0))
    d["is_agent"] = bool(d.get("is_agent", 0))
    return d


def _parse_experiment(d: dict) -> dict:
    for field in ("config_a", "config_b"):
        if isinstance(d.get(field), str):
            d[field] = json.loads(d[field])
    if d.get("significant") is not None:
        d["significant"] = bool(d["significant"])
    return d


def _parse_comparison_result(d: dict) -> dict:
    for field in ("config_a_retrieval_metrics", "config_b_retrieval_metrics",
                   "config_a_generation_metrics", "config_b_generation_metrics"):
        if isinstance(d.get(field), str):
            d[field] = json.loads(d[field])
    return d


def _parse_human_review(d: dict) -> dict:
    for field in ("retrieved_chunks", "config"):
        if isinstance(d.get(field), str):
            d[field] = json.loads(d[field])
    return d


def _parse_red_team(d: dict) -> dict:
    for field in ("last_retrieved_chunks", "config"):
        if isinstance(d.get(field), str):
            d[field] = json.loads(d[field])
    return d


def _parse_suite_run(d: dict) -> dict:
    if isinstance(d.get("config"), str):
        d["config"] = json.loads(d["config"])
    if d.get("overall_passed") is not None:
        d["overall_passed"] = bool(d["overall_passed"])
    return d
