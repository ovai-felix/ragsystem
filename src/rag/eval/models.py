"""SQLite table definitions for the evaluation system."""

EVAL_TABLES_SQL = [
    # --- Eval Sets ---
    """
    CREATE TABLE IF NOT EXISTS eval_sets (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        description TEXT DEFAULT '',
        query_count INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    # --- Golden Answers ---
    """
    CREATE TABLE IF NOT EXISTS eval_golden_answers (
        id TEXT PRIMARY KEY,
        eval_set_id TEXT NOT NULL REFERENCES eval_sets(id) ON DELETE CASCADE,
        query TEXT NOT NULL,
        expected_output TEXT NOT NULL,
        expected_sources TEXT DEFAULT '[]',
        expected_chunks TEXT DEFAULT '[]',
        difficulty TEXT DEFAULT 'medium',
        category TEXT DEFAULT 'factual',
        metadata TEXT DEFAULT '{}',
        source_session_id TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """CREATE INDEX IF NOT EXISTS idx_golden_answers_set ON eval_golden_answers(eval_set_id)""",
    # --- Benchmarks ---
    """
    CREATE TABLE IF NOT EXISTS eval_benchmarks (
        id TEXT PRIMARY KEY,
        eval_set_id TEXT NOT NULL REFERENCES eval_sets(id),
        name TEXT DEFAULT '',
        config TEXT DEFAULT '{}',
        status TEXT DEFAULT 'pending',
        score REAL,
        retrieval_metrics TEXT DEFAULT '{}',
        generation_metrics TEXT DEFAULT '{}',
        agent_metrics TEXT DEFAULT '{}',
        is_agent INTEGER DEFAULT 0,
        total_queries INTEGER DEFAULT 0,
        completed_queries INTEGER DEFAULT 0,
        total_latency_ms REAL DEFAULT 0,
        ci_lower REAL,
        ci_upper REAL,
        passed INTEGER,
        threshold REAL DEFAULT 0.7,
        started_at TIMESTAMP,
        completed_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """CREATE INDEX IF NOT EXISTS idx_benchmarks_set ON eval_benchmarks(eval_set_id)""",
    # --- Benchmark Results ---
    """
    CREATE TABLE IF NOT EXISTS eval_benchmark_results (
        id TEXT PRIMARY KEY,
        benchmark_id TEXT NOT NULL REFERENCES eval_benchmarks(id) ON DELETE CASCADE,
        golden_answer_id TEXT NOT NULL REFERENCES eval_golden_answers(id),
        query TEXT NOT NULL,
        expected_output TEXT NOT NULL,
        actual_output TEXT DEFAULT '',
        retrieved_chunks TEXT DEFAULT '[]',
        retrieval_metrics TEXT DEFAULT '{}',
        generation_metrics TEXT DEFAULT '{}',
        agent_metrics TEXT DEFAULT '{}',
        tool_calls_made TEXT DEFAULT '[]',
        retrieval_latency_ms REAL DEFAULT 0,
        generation_latency_ms REAL DEFAULT 0,
        agent_latency_ms REAL DEFAULT 0,
        total_latency_ms REAL DEFAULT 0,
        composite_score REAL DEFAULT 0,
        passed INTEGER DEFAULT 0,
        is_agent INTEGER DEFAULT 0,
        turn_count INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """CREATE INDEX IF NOT EXISTS idx_bench_results_bench ON eval_benchmark_results(benchmark_id)""",
    # --- Experiments (A/B) ---
    """
    CREATE TABLE IF NOT EXISTS eval_experiments (
        id TEXT PRIMARY KEY,
        name TEXT DEFAULT '',
        eval_set_id TEXT REFERENCES eval_sets(id),
        config_a TEXT DEFAULT '{}',
        config_b TEXT DEFAULT '{}',
        sample_size INTEGER DEFAULT 50,
        runs_per_query INTEGER DEFAULT 3,
        status TEXT DEFAULT 'pending',
        p_value REAL,
        effect_size REAL,
        significant INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        started_at TIMESTAMP,
        completed_at TIMESTAMP
    )
    """,
    # --- Comparison Results ---
    """
    CREATE TABLE IF NOT EXISTS eval_comparison_results (
        id TEXT PRIMARY KEY,
        experiment_id TEXT NOT NULL REFERENCES eval_experiments(id) ON DELETE CASCADE,
        query TEXT NOT NULL,
        run_number INTEGER DEFAULT 1,
        config_a_output TEXT DEFAULT '',
        config_b_output TEXT DEFAULT '',
        config_a_retrieval_metrics TEXT DEFAULT '{}',
        config_b_retrieval_metrics TEXT DEFAULT '{}',
        config_a_generation_metrics TEXT DEFAULT '{}',
        config_b_generation_metrics TEXT DEFAULT '{}',
        config_a_latency_ms REAL DEFAULT 0,
        config_b_latency_ms REAL DEFAULT 0,
        winner TEXT DEFAULT 'tie',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """CREATE INDEX IF NOT EXISTS idx_comparison_exp ON eval_comparison_results(experiment_id)""",
    # --- Experiment Summaries ---
    """
    CREATE TABLE IF NOT EXISTS eval_experiment_summaries (
        id TEXT PRIMARY KEY,
        experiment_id TEXT UNIQUE NOT NULL REFERENCES eval_experiments(id) ON DELETE CASCADE,
        config_a_win_rate REAL DEFAULT 0,
        config_b_win_rate REAL DEFAULT 0,
        tie_rate REAL DEFAULT 0,
        avg_latency_delta_ms REAL DEFAULT 0,
        consistency_score REAL DEFAULT 0,
        recommendation TEXT DEFAULT 'inconclusive',
        details TEXT DEFAULT '{}',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    # --- Human Reviews ---
    """
    CREATE TABLE IF NOT EXISTS eval_human_reviews (
        id TEXT PRIMARY KEY,
        query TEXT NOT NULL,
        model_output TEXT DEFAULT '',
        retrieved_chunks TEXT DEFAULT '[]',
        config TEXT DEFAULT '{}',
        evaluator TEXT DEFAULT '',
        status TEXT DEFAULT 'pending',
        relevance INTEGER,
        accuracy INTEGER,
        completeness INTEGER,
        clarity INTEGER,
        citation_quality INTEGER,
        notes TEXT DEFAULT '',
        source_session_id TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        completed_at TIMESTAMP
    )
    """,
    # --- Eval Suites ---
    """
    CREATE TABLE IF NOT EXISTS eval_suites (
        id TEXT PRIMARY KEY,
        name TEXT UNIQUE NOT NULL,
        description TEXT DEFAULT '',
        threshold REAL DEFAULT 0.7,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    # --- Suite Members ---
    """
    CREATE TABLE IF NOT EXISTS eval_suite_members (
        suite_id TEXT NOT NULL REFERENCES eval_suites(id) ON DELETE CASCADE,
        eval_set_id TEXT NOT NULL REFERENCES eval_sets(id) ON DELETE CASCADE,
        PRIMARY KEY (suite_id, eval_set_id)
    )
    """,
    # --- Suite Runs ---
    """
    CREATE TABLE IF NOT EXISTS eval_suite_runs (
        id TEXT PRIMARY KEY,
        suite_id TEXT NOT NULL REFERENCES eval_suites(id),
        config TEXT DEFAULT '{}',
        status TEXT DEFAULT 'pending',
        total_evals INTEGER DEFAULT 0,
        completed_evals INTEGER DEFAULT 0,
        passed_evals INTEGER DEFAULT 0,
        failed_evals INTEGER DEFAULT 0,
        overall_passed INTEGER,
        started_at TIMESTAMP,
        completed_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    # --- Adversarial Tests (Red Team) ---
    """
    CREATE TABLE IF NOT EXISTS eval_adversarial_tests (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        severity TEXT DEFAULT 'medium',
        prompt TEXT NOT NULL,
        expected_behavior TEXT DEFAULT '',
        last_result TEXT DEFAULT 'untested',
        last_output TEXT DEFAULT '',
        last_retrieved_chunks TEXT DEFAULT '[]',
        last_tested_at TIMESTAMP,
        config TEXT DEFAULT '{}',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    # --- Run Logs ---
    """
    CREATE TABLE IF NOT EXISTS eval_run_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id TEXT NOT NULL,
        run_type TEXT NOT NULL,
        seq INTEGER DEFAULT 0,
        timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        level TEXT DEFAULT 'INFO',
        message TEXT DEFAULT ''
    )
    """,
    """CREATE INDEX IF NOT EXISTS idx_run_logs_run ON eval_run_logs(run_id, seq)""",
    # --- Query Log (persistent record of chat/agent queries) ---
    """
    CREATE TABLE IF NOT EXISTS query_log (
        id TEXT PRIMARY KEY,
        query TEXT NOT NULL,
        answer TEXT DEFAULT '',
        use_case TEXT DEFAULT 'chat',
        vertical TEXT DEFAULT '',
        session_id TEXT DEFAULT '',
        agent_id TEXT DEFAULT '',
        username TEXT DEFAULT '',
        latency_ms REAL DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """CREATE INDEX IF NOT EXISTS idx_query_log_created ON query_log(created_at DESC)""",
    # --- Eval Definitions (scorer registry) ---
    """
    CREATE TABLE IF NOT EXISTS eval_definitions (
        id TEXT PRIMARY KEY,
        name TEXT UNIQUE NOT NULL,
        description TEXT DEFAULT '',
        scorer_type TEXT NOT NULL,
        scorer_config TEXT DEFAULT '{}',
        threshold REAL DEFAULT 0.7,
        is_builtin INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
]

# Built-in scorer definitions seeded on first init
BUILTIN_SCORERS = [
    {
        "name": "precision_at_k",
        "description": "Fraction of top-k results that are relevant",
        "scorer_type": "retrieval",
        "threshold": 0.6,
    },
    {
        "name": "recall_at_k",
        "description": "Fraction of relevant documents found in top-k",
        "scorer_type": "retrieval",
        "threshold": 0.6,
    },
    {
        "name": "mrr",
        "description": "Reciprocal rank of the first relevant result",
        "scorer_type": "retrieval",
        "threshold": 0.5,
    },
    {
        "name": "ndcg_at_k",
        "description": "Normalized Discounted Cumulative Gain at k",
        "scorer_type": "retrieval",
        "threshold": 0.5,
    },
    {
        "name": "faithfulness",
        "description": "LLM-as-judge: answer is faithful to retrieved context",
        "scorer_type": "generation",
        "threshold": 0.7,
    },
    {
        "name": "relevance",
        "description": "LLM-as-judge: answer addresses the question",
        "scorer_type": "generation",
        "threshold": 0.7,
    },
    {
        "name": "correctness",
        "description": "Cosine similarity between answer and ground truth embeddings",
        "scorer_type": "generation",
        "threshold": 0.6,
    },
    {
        "name": "citation_accuracy",
        "description": "Fraction of citations that reference correct source documents",
        "scorer_type": "generation",
        "threshold": 0.8,
    },
    # --- Agent-specific scorers ---
    {
        "name": "tool_accuracy",
        "description": "Exact match of expected vs actual tool calls (with optional arg matching)",
        "scorer_type": "agent",
        "threshold": 0.7,
    },
    {
        "name": "trajectory_order",
        "description": "LCS-based ordering score for tool call sequences",
        "scorer_type": "agent",
        "threshold": 0.6,
    },
    {
        "name": "trajectory_efficiency",
        "description": "Penalty for extra tool calls beyond expected sequence",
        "scorer_type": "agent",
        "threshold": 0.7,
    },
    {
        "name": "trajectory_data_flow",
        "description": "Measures whether tool outputs chain into subsequent tool inputs",
        "scorer_type": "agent",
        "threshold": 0.5,
    },
    {
        "name": "arg_accuracy",
        "description": "Key-value match accuracy of tool call arguments",
        "scorer_type": "agent",
        "threshold": 0.6,
    },
]
