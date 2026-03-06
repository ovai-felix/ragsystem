"""Benchmark orchestration — runs eval sets through the RAG pipeline or agent engine."""

import asyncio
import json
import logging
import sqlite3
import time
import uuid
from datetime import datetime, timezone

from rag.config import settings
from rag.eval.judge_service import create_judge
from rag.eval.log_service import append_log
from rag.eval.scoring_service import ScoringService
from rag.eval.stats_service import bootstrap_ci
from rag.generator import Generator, build_citations, build_context_block
from rag.retriever import Retriever

logger = logging.getLogger(__name__)


def _run_async(coro):
    """Run an async coroutine from synchronous code (BackgroundTask context)."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        # Already in an async context — create a new thread
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(asyncio.run, coro)
            return future.result()
    else:
        return asyncio.run(coro)


def _db():
    conn = sqlite3.connect(str(settings.sqlite_db_path))
    conn.row_factory = sqlite3.Row
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_benchmark(benchmark_id: str) -> None:
    """Execute a benchmark run. Called from BackgroundTask."""
    conn = _db()
    try:
        bench = dict(conn.execute(
            "SELECT * FROM eval_benchmarks WHERE id = ?", (benchmark_id,)
        ).fetchone())
    finally:
        conn.close()

    config = json.loads(bench["config"])
    eval_set_id = bench["eval_set_id"]
    threshold = bench["threshold"]

    # Update status to running
    conn = _db()
    try:
        conn.execute(
            "UPDATE eval_benchmarks SET status = 'running', started_at = ? WHERE id = ?",
            (_now(), benchmark_id),
        )
        conn.commit()
    finally:
        conn.close()

    append_log(benchmark_id, "benchmark", f"Starting benchmark (config: {json.dumps(config)})")

    # Load golden answers
    conn = _db()
    try:
        golden_answers = [
            dict(r) for r in conn.execute(
                "SELECT * FROM eval_golden_answers WHERE eval_set_id = ? ORDER BY created_at",
                (eval_set_id,),
            ).fetchall()
        ]
    finally:
        conn.close()

    if not golden_answers:
        _fail_benchmark(benchmark_id, "No golden answers found in eval set")
        return

    append_log(benchmark_id, "benchmark", f"Loaded {len(golden_answers)} golden answers")

    # Initialize pipeline components based on config
    try:
        retriever = Retriever()
        generator = _create_generator(config)
        judge = create_judge(
            provider=config.get("judge_provider", "openai"),
            model=config.get("judge_model", "gpt-4o"),
        )
        embedder = retriever.embedder
        scorer = ScoringService(threshold=threshold)
    except Exception as e:
        _fail_benchmark(benchmark_id, f"Failed to initialize pipeline: {e}")
        return

    # Run each golden answer
    all_scores: list[float] = []
    all_retrieval_metrics: list[dict] = []
    all_generation_metrics: list[dict] = []

    for i, ga in enumerate(golden_answers):
        ga_id = ga["id"]
        query = ga["query"]
        expected_output = ga["expected_output"]
        expected_sources = json.loads(ga.get("expected_sources", "[]"))
        expected_chunks = json.loads(ga.get("expected_chunks", "[]"))
        relevant_ids = set(expected_chunks)

        append_log(
            benchmark_id, "benchmark",
            f"[{i+1}/{len(golden_answers)}] Query: {query[:80]}..."
        )

        try:
            # Retrieve
            t_ret = time.time()
            top_k = config.get("top_k", 5)
            use_reranker = config.get("use_reranker", True)
            chunks = retriever.retrieve(query, top_k=top_k, rerank=use_reranker)
            retrieval_latency = (time.time() - t_ret) * 1000

            retrieved_ids = [c.chunk_id for c in chunks]
            context = build_context_block(chunks)
            citation_sources = [c.source_path for c in chunks]

            # Generate
            t_gen = time.time()
            answer = generator.llm.generate(query, context)
            generation_latency = (time.time() - t_gen) * 1000

            # Score
            result = scorer.score_full(
                retrieved_ids=retrieved_ids,
                relevant_ids=relevant_ids,
                answer=answer,
                expected_output=expected_output,
                context=context,
                query=query,
                citation_sources=citation_sources,
                expected_sources=expected_sources,
                judge_llm=judge,
                embedder=embedder,
                k=top_k,
            )

            total_latency = retrieval_latency + generation_latency
            all_scores.append(result.composite_score)
            all_retrieval_metrics.append(result.retrieval_metrics)
            all_generation_metrics.append(result.generation_metrics)

            # Persist result
            result_id = str(uuid.uuid4())
            conn = _db()
            try:
                conn.execute(
                    """INSERT INTO eval_benchmark_results
                       (id, benchmark_id, golden_answer_id, query, expected_output, actual_output,
                        retrieved_chunks, retrieval_metrics, generation_metrics,
                        retrieval_latency_ms, generation_latency_ms, total_latency_ms,
                        composite_score, passed)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        result_id, benchmark_id, ga_id, query, expected_output, answer,
                        json.dumps([{"chunk_id": c.chunk_id, "source_path": c.source_path, "score": c.score, "text": c.text[:500]} for c in chunks]),
                        json.dumps(result.retrieval_metrics),
                        json.dumps(result.generation_metrics),
                        retrieval_latency, generation_latency, total_latency,
                        result.composite_score, int(result.passed),
                    ),
                )
                conn.execute(
                    "UPDATE eval_benchmarks SET completed_queries = ? WHERE id = ?",
                    (i + 1, benchmark_id),
                )
                conn.commit()
            finally:
                conn.close()

            status_icon = "pass" if result.passed else "FAIL"
            append_log(
                benchmark_id, "benchmark",
                f"  -> composite: {result.composite_score:.3f} [{status_icon}] "
                f"(ret: {retrieval_latency:.0f}ms, gen: {generation_latency:.0f}ms)"
            )

        except Exception as e:
            logger.exception("Error scoring query %s", query[:60])
            append_log(benchmark_id, "benchmark", f"  -> ERROR: {e}", level="ERROR")
            all_scores.append(0.0)

    # Compute aggregates
    if all_scores:
        avg_score = sum(all_scores) / len(all_scores)
        ci_lower, ci_upper = bootstrap_ci(all_scores)

        avg_ret = _avg_metrics(all_retrieval_metrics)
        avg_gen = _avg_metrics(all_generation_metrics)
        total_latency = sum(
            r.get("retrieval_latency_ms", 0) + r.get("generation_latency_ms", 0)
            for r in all_retrieval_metrics
        )
    else:
        avg_score = 0.0
        ci_lower, ci_upper = 0.0, 0.0
        avg_ret, avg_gen = {}, {}
        total_latency = 0.0

    passed = int(avg_score >= threshold)

    conn = _db()
    try:
        conn.execute(
            """UPDATE eval_benchmarks SET
                status = 'completed', score = ?, retrieval_metrics = ?,
                generation_metrics = ?, total_latency_ms = ?,
                ci_lower = ?, ci_upper = ?, passed = ?, completed_at = ?
               WHERE id = ?""",
            (
                avg_score, json.dumps(avg_ret), json.dumps(avg_gen),
                total_latency, ci_lower, ci_upper, passed, _now(), benchmark_id,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    append_log(
        benchmark_id, "benchmark",
        f"Benchmark complete: score={avg_score:.3f} [CI: {ci_lower:.3f}-{ci_upper:.3f}] "
        f"passed={bool(passed)}"
    )


def _create_generator(config: dict) -> Generator:
    """Create a Generator with the specified config overrides."""
    from rag.config import Settings
    overrides = {}
    if config.get("llm_provider"):
        overrides["llm_provider"] = config["llm_provider"]
    if config.get("llm_model"):
        provider = config.get("llm_provider", "openai")
        if provider == "openai":
            overrides["openai_chat_model"] = config["llm_model"]
        elif provider == "anthropic":
            overrides["anthropic_chat_model"] = config["llm_model"]
    cfg = Settings(**{**settings.model_dump(), **overrides})
    return Generator(cfg=cfg)


def _avg_metrics(metrics_list: list[dict]) -> dict:
    """Average a list of metric dicts."""
    if not metrics_list:
        return {}
    keys = metrics_list[0].keys()
    result = {}
    for k in keys:
        vals = [m.get(k, 0.0) for m in metrics_list if isinstance(m.get(k), (int, float))]
        result[k] = sum(vals) / len(vals) if vals else 0.0
    return result


def _fail_benchmark(benchmark_id: str, error_msg: str) -> None:
    logger.error("Benchmark %s failed: %s", benchmark_id, error_msg)
    append_log(benchmark_id, "benchmark", f"FAILED: {error_msg}", level="ERROR")
    conn = _db()
    try:
        conn.execute(
            "UPDATE eval_benchmarks SET status = 'failed', completed_at = ? WHERE id = ?",
            (_now(), benchmark_id),
        )
        conn.commit()
    finally:
        conn.close()


# ============================================================
# Agent Benchmark Runner
# ============================================================


def run_agent_benchmark(benchmark_id: str) -> None:
    """Execute a benchmark through the agent engine instead of Retriever->Generator.

    Uses the same golden answers but routes through AgentEngine.run().
    Collects tool calls, trajectory, and agent metrics alongside generation quality.
    """
    conn = _db()
    try:
        bench = dict(conn.execute(
            "SELECT * FROM eval_benchmarks WHERE id = ?", (benchmark_id,)
        ).fetchone())
    finally:
        conn.close()

    config = json.loads(bench["config"])
    eval_set_id = bench["eval_set_id"]
    threshold = bench["threshold"]

    conn = _db()
    try:
        conn.execute(
            "UPDATE eval_benchmarks SET status = 'running', started_at = ?, is_agent = 1 WHERE id = ?",
            (_now(), benchmark_id),
        )
        conn.commit()
    finally:
        conn.close()

    append_log(benchmark_id, "benchmark", f"Starting agent benchmark (config: {json.dumps(config)})")

    # Load golden answers
    conn = _db()
    try:
        golden_answers = [
            dict(r) for r in conn.execute(
                "SELECT * FROM eval_golden_answers WHERE eval_set_id = ? ORDER BY created_at",
                (eval_set_id,),
            ).fetchall()
        ]
    finally:
        conn.close()

    if not golden_answers:
        _fail_benchmark(benchmark_id, "No golden answers found in eval set")
        return

    append_log(benchmark_id, "benchmark", f"Loaded {len(golden_answers)} golden answers (agent mode)")

    # Initialize agent engine
    try:
        from rag.agents.engine import AgentEngine
        from rag.agents.llm import AgentLLM
        from rag.agents.tools import create_default_registry

        generator = _create_generator(config)
        llm = AgentLLM(generator=generator)
        registry = create_default_registry()
        engine = AgentEngine(llm=llm, tool_registry=registry)

        judge = create_judge(
            provider=config.get("judge_provider", "openai"),
            model=config.get("judge_model", "gpt-4o"),
        )
        retriever = Retriever()
        embedder = retriever.embedder
        scorer = ScoringService(threshold=threshold)
    except Exception as e:
        _fail_benchmark(benchmark_id, f"Failed to initialize agent pipeline: {e}")
        return

    all_scores: list[float] = []
    all_agent_metrics: list[dict] = []
    all_generation_metrics: list[dict] = []

    for i, ga in enumerate(golden_answers):
        ga_id = ga["id"]
        query = ga["query"]
        expected_output = ga["expected_output"]
        metadata = json.loads(ga.get("metadata", "{}"))
        expected_sources = json.loads(ga.get("expected_sources", "[]"))

        is_multi_turn = metadata.get("multi_turn", False)
        expected_tools = metadata.get("expected_tools")

        append_log(
            benchmark_id, "benchmark",
            f"[{i+1}/{len(golden_answers)}] {'(multi-turn) ' if is_multi_turn else ''}Query: {query[:80]}..."
        )

        try:
            t0 = time.time()

            if is_multi_turn:
                # Run all turns sequentially in one agent conversation
                turns = metadata.get("turns", [])
                from rag.agents.models import AgentState
                state = AgentState(query=turns[0]["query"], use_case=config.get("use_case", ""))
                all_tool_calls = []

                for t_idx, turn in enumerate(turns):
                    state.query = turn["query"]
                    state.status = state.status.__class__("idle")
                    state = _run_async(engine.run(state))

                    # Collect tool calls from this turn's steps
                    for step in state.steps:
                        tool_name = step.get("tool_name") or step.get("tool")
                        if step.get("node") == "executor" and tool_name:
                            all_tool_calls.append({
                                "name": tool_name,
                                "args": step.get("tool_args", {}),
                                "result": str(step.get("result", ""))[:500],
                            })

                    append_log(
                        benchmark_id, "benchmark",
                        f"  turn {t_idx+1}/{len(turns)}: {turn['query'][:60]} ({len(state.steps)} steps)"
                    )

                answer = state.final_answer or ""
                agent_latency = (time.time() - t0) * 1000
                actual_tools = all_tool_calls
                turn_count = len(turns)

            else:
                # Single-turn agent execution
                from rag.agents.models import AgentState
                state = AgentState(query=query, use_case=config.get("use_case", ""))
                state = _run_async(engine.run(state))

                answer = state.final_answer or ""
                agent_latency = (time.time() - t0) * 1000

                actual_tools = []
                for step in state.steps:
                    tool_name = step.get("tool_name") or step.get("tool")
                    if step.get("node") == "executor" and tool_name:
                        actual_tools.append({
                            "name": tool_name,
                            "args": step.get("tool_args", {}),
                            "result": str(step.get("result", ""))[:500],
                        })
                turn_count = 0

            tool_count = len(actual_tools)
            append_log(
                benchmark_id, "benchmark",
                f"  -> agent responded in {agent_latency:.0f}ms ({tool_count} tool call{'s' if tool_count != 1 else ''}, {state.step_count} steps)"
            )

            # Score: generation quality (faithfulness, relevance, correctness) + agent metrics
            gen_metrics = scorer.score_generation(
                answer=answer,
                expected_output=expected_output,
                context="\n".join(state.working_memory),
                query=query,
                citation_sources=[],
                expected_sources=expected_sources,
                judge_llm=judge,
                embedder=embedder,
            )
            agent_m = scorer.score_agent(expected_tools, actual_tools, strict_args=True)
            composite = scorer.compute_composite({}, gen_metrics, agent_m)
            passed = composite >= threshold

            all_scores.append(composite)
            all_agent_metrics.append(agent_m)
            all_generation_metrics.append(gen_metrics)

            # Persist result
            result_id = str(uuid.uuid4())
            conn = _db()
            try:
                conn.execute(
                    """INSERT INTO eval_benchmark_results
                       (id, benchmark_id, golden_answer_id, query, expected_output, actual_output,
                        retrieval_metrics, generation_metrics, agent_metrics, tool_calls_made,
                        agent_latency_ms, total_latency_ms,
                        composite_score, passed, is_agent, turn_count)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        result_id, benchmark_id, ga_id, query, expected_output, answer,
                        json.dumps({}),
                        json.dumps(gen_metrics),
                        json.dumps(agent_m),
                        json.dumps(actual_tools),
                        agent_latency, agent_latency,
                        composite, int(passed), 1, turn_count,
                    ),
                )
                conn.execute(
                    "UPDATE eval_benchmarks SET completed_queries = ? WHERE id = ?",
                    (i + 1, benchmark_id),
                )
                conn.commit()
            finally:
                conn.close()

            status_icon = "pass" if passed else "FAIL"
            append_log(
                benchmark_id, "benchmark",
                f"  -> composite: {composite:.3f} [{status_icon}] "
                f"(tools: {agent_m.get('tool_accuracy', 0):.2f}, traj: {agent_m.get('trajectory_order', 0):.2f})"
            )

        except Exception as e:
            logger.exception("Error in agent query %s", query[:60])
            append_log(benchmark_id, "benchmark", f"  -> ERROR: {e}", level="ERROR")
            all_scores.append(0.0)

    # Compute aggregates
    if all_scores:
        avg_score = sum(all_scores) / len(all_scores)
        ci_lower, ci_upper = bootstrap_ci(all_scores)
        avg_agent = _avg_metrics(all_agent_metrics)
        avg_gen = _avg_metrics(all_generation_metrics)
    else:
        avg_score = 0.0
        ci_lower, ci_upper = 0.0, 0.0
        avg_agent, avg_gen = {}, {}

    passed = int(avg_score >= threshold)

    conn = _db()
    try:
        conn.execute(
            """UPDATE eval_benchmarks SET
                status = 'completed', score = ?, retrieval_metrics = '{}',
                generation_metrics = ?, agent_metrics = ?,
                total_latency_ms = 0,
                ci_lower = ?, ci_upper = ?, passed = ?, is_agent = 1, completed_at = ?
               WHERE id = ?""",
            (
                avg_score, json.dumps(avg_gen), json.dumps(avg_agent),
                ci_lower, ci_upper, passed, _now(), benchmark_id,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    append_log(
        benchmark_id, "benchmark",
        f"Agent benchmark complete: score={avg_score:.3f} [CI: {ci_lower:.3f}-{ci_upper:.3f}] "
        f"passed={bool(passed)}"
    )
