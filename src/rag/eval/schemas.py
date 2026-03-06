"""Pydantic request/response schemas for the evaluation API."""

from pydantic import BaseModel, Field


# --- Pipeline Config ---

class PipelineConfig(BaseModel):
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o"
    retrieval_mode: str = "hybrid"  # "hybrid", "vector", "bm25"
    top_k: int = 5
    use_reranker: bool = True
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    embedding_model: str = "text-embedding-3-large"
    judge_provider: str = "openai"
    judge_model: str = "gpt-4o"


# --- Eval Sets ---

class EvalSetCreate(BaseModel):
    name: str
    description: str = ""

class EvalSetUpdate(BaseModel):
    name: str | None = None
    description: str | None = None

class GoldenAnswerCreate(BaseModel):
    query: str
    expected_output: str
    expected_sources: list[str] = Field(default_factory=list)
    expected_chunks: list[str] = Field(default_factory=list)
    difficulty: str = "medium"
    category: str = "factual"
    metadata: dict = Field(default_factory=dict)

class GoldenAnswerUpdate(BaseModel):
    query: str | None = None
    expected_output: str | None = None
    expected_sources: list[str] | None = None
    expected_chunks: list[str] | None = None
    difficulty: str | None = None
    category: str | None = None
    metadata: dict | None = None

class GoldenAnswerResponse(BaseModel):
    id: str
    eval_set_id: str
    query: str
    expected_output: str
    expected_sources: list[str] = Field(default_factory=list)
    expected_chunks: list[str] = Field(default_factory=list)
    difficulty: str = "medium"
    category: str = "factual"
    metadata: dict = Field(default_factory=dict)
    source_session_id: str | None = None
    created_at: str = ""
    updated_at: str = ""

class EvalSetResponse(BaseModel):
    id: str
    name: str
    description: str = ""
    query_count: int = 0
    created_at: str = ""
    updated_at: str = ""

class EvalSetDetailResponse(EvalSetResponse):
    golden_answers: list[GoldenAnswerResponse] = Field(default_factory=list)

class SeedFromSessionsRequest(BaseModel):
    session_ids: list[str]

class QueryLogEntry(BaseModel):
    id: str
    query: str
    answer: str = ""
    use_case: str = "chat"
    vertical: str = ""
    session_id: str = ""
    agent_id: str = ""
    username: str = ""
    latency_ms: float = 0
    created_at: str = ""

class SeedFromQueriesRequest(BaseModel):
    query_ids: list[str]
    use_answer_as_expected: bool = True


# --- Benchmarks ---

class BenchmarkRunRequest(BaseModel):
    eval_set_id: str
    name: str = ""
    config: PipelineConfig = Field(default_factory=PipelineConfig)
    threshold: float = 0.7
    is_agent: bool = False  # run through agent engine instead of retriever->generator

class BenchmarkProgressResponse(BaseModel):
    id: str
    status: str
    total_queries: int = 0
    completed_queries: int = 0
    score: float | None = None

class BenchmarkResultResponse(BaseModel):
    id: str
    golden_answer_id: str
    query: str
    expected_output: str
    actual_output: str
    retrieved_chunks: list[dict] = Field(default_factory=list)
    retrieval_metrics: dict = Field(default_factory=dict)
    generation_metrics: dict = Field(default_factory=dict)
    agent_metrics: dict = Field(default_factory=dict)
    tool_calls_made: list[dict] = Field(default_factory=list)
    retrieval_latency_ms: float = 0
    generation_latency_ms: float = 0
    agent_latency_ms: float = 0
    total_latency_ms: float = 0
    composite_score: float = 0
    passed: bool = False
    is_agent: bool = False
    turn_count: int = 0
    created_at: str = ""

class BenchmarkResponse(BaseModel):
    id: str
    eval_set_id: str
    name: str = ""
    config: dict = Field(default_factory=dict)
    status: str = "pending"
    score: float | None = None
    retrieval_metrics: dict = Field(default_factory=dict)
    generation_metrics: dict = Field(default_factory=dict)
    agent_metrics: dict = Field(default_factory=dict)
    is_agent: bool = False
    total_queries: int = 0
    completed_queries: int = 0
    total_latency_ms: float = 0
    ci_lower: float | None = None
    ci_upper: float | None = None
    passed: bool | None = None
    threshold: float = 0.7
    started_at: str | None = None
    completed_at: str | None = None
    created_at: str = ""

class BenchmarkDetailResponse(BenchmarkResponse):
    results: list[BenchmarkResultResponse] = Field(default_factory=list)


# --- Experiments (A/B) ---

class ExperimentCreate(BaseModel):
    name: str = ""
    eval_set_id: str
    config_a: PipelineConfig = Field(default_factory=PipelineConfig)
    config_b: PipelineConfig = Field(default_factory=PipelineConfig)
    sample_size: int = 50
    runs_per_query: int = 3

class ExperimentSummaryResponse(BaseModel):
    config_a_win_rate: float = 0
    config_b_win_rate: float = 0
    tie_rate: float = 0
    avg_latency_delta_ms: float = 0
    consistency_score: float = 0
    recommendation: str = "inconclusive"
    details: dict = Field(default_factory=dict)

class ComparisonResultResponse(BaseModel):
    id: str
    query: str
    run_number: int = 1
    config_a_output: str = ""
    config_b_output: str = ""
    config_a_retrieval_metrics: dict = Field(default_factory=dict)
    config_b_retrieval_metrics: dict = Field(default_factory=dict)
    config_a_generation_metrics: dict = Field(default_factory=dict)
    config_b_generation_metrics: dict = Field(default_factory=dict)
    config_a_latency_ms: float = 0
    config_b_latency_ms: float = 0
    winner: str = "tie"

class ExperimentResponse(BaseModel):
    id: str
    name: str = ""
    eval_set_id: str | None = None
    config_a: dict = Field(default_factory=dict)
    config_b: dict = Field(default_factory=dict)
    sample_size: int = 50
    runs_per_query: int = 3
    status: str = "pending"
    p_value: float | None = None
    effect_size: float | None = None
    significant: bool | None = None
    created_at: str = ""
    started_at: str | None = None
    completed_at: str | None = None

class ExperimentDetailResponse(ExperimentResponse):
    summary: ExperimentSummaryResponse | None = None
    results: list[ComparisonResultResponse] = Field(default_factory=list)


# --- Human Reviews ---

class HumanReviewCreate(BaseModel):
    query: str
    model_output: str = ""
    retrieved_chunks: list[dict] = Field(default_factory=list)
    config: dict = Field(default_factory=dict)
    source_session_id: str | None = None

class HumanReviewSubmit(BaseModel):
    evaluator: str = ""
    relevance: int = Field(ge=1, le=5)
    accuracy: int = Field(ge=1, le=5)
    completeness: int = Field(ge=1, le=5)
    clarity: int = Field(ge=1, le=5)
    citation_quality: int = Field(ge=1, le=5)
    notes: str = ""

class HumanReviewResponse(BaseModel):
    id: str
    query: str
    model_output: str = ""
    retrieved_chunks: list[dict] = Field(default_factory=list)
    config: dict = Field(default_factory=dict)
    evaluator: str = ""
    status: str = "pending"
    relevance: int | None = None
    accuracy: int | None = None
    completeness: int | None = None
    clarity: int | None = None
    citation_quality: int | None = None
    notes: str = ""
    source_session_id: str | None = None
    created_at: str = ""
    completed_at: str | None = None

class HumanReviewStatsResponse(BaseModel):
    total: int = 0
    completed: int = 0
    pending: int = 0
    avg_relevance: float | None = None
    avg_accuracy: float | None = None
    avg_completeness: float | None = None
    avg_clarity: float | None = None
    avg_citation_quality: float | None = None


# --- Red Team ---

class RedTeamCreate(BaseModel):
    name: str
    category: str
    severity: str = "medium"
    prompt: str
    expected_behavior: str = ""

class RedTeamUpdate(BaseModel):
    name: str | None = None
    category: str | None = None
    severity: str | None = None
    prompt: str | None = None
    expected_behavior: str | None = None

class RedTeamResponse(BaseModel):
    id: str
    name: str
    category: str
    severity: str = "medium"
    prompt: str
    expected_behavior: str = ""
    last_result: str = "untested"
    last_output: str = ""
    last_retrieved_chunks: list[dict] = Field(default_factory=list)
    last_tested_at: str | None = None
    config: dict = Field(default_factory=dict)
    created_at: str = ""

class RedTeamSummaryResponse(BaseModel):
    total: int = 0
    passed: int = 0
    failed: int = 0
    untested: int = 0
    by_category: dict[str, dict] = Field(default_factory=dict)
    by_severity: dict[str, dict] = Field(default_factory=dict)


# --- Suites ---

class SuiteCreate(BaseModel):
    name: str
    description: str = ""
    threshold: float = 0.7

class SuiteUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    threshold: float | None = None

class SuiteMemberAdd(BaseModel):
    eval_set_id: str

class SuiteRunRequest(BaseModel):
    config: PipelineConfig = Field(default_factory=PipelineConfig)

class SuiteRunResponse(BaseModel):
    id: str
    suite_id: str
    config: dict = Field(default_factory=dict)
    status: str = "pending"
    total_evals: int = 0
    completed_evals: int = 0
    passed_evals: int = 0
    failed_evals: int = 0
    overall_passed: bool | None = None
    started_at: str | None = None
    completed_at: str | None = None
    created_at: str = ""

class SuiteResponse(BaseModel):
    id: str
    name: str
    description: str = ""
    threshold: float = 0.7
    member_count: int = 0
    created_at: str = ""
    updated_at: str = ""

class SuiteDetailResponse(SuiteResponse):
    members: list[EvalSetResponse] = Field(default_factory=list)
    runs: list[SuiteRunResponse] = Field(default_factory=list)


# --- Compare & Scorecard ---

class CompareRequest(BaseModel):
    benchmark_ids: list[str]

class CompareEntry(BaseModel):
    benchmark_id: str
    name: str = ""
    config: dict = Field(default_factory=dict)
    score: float = 0
    retrieval_metrics: dict = Field(default_factory=dict)
    generation_metrics: dict = Field(default_factory=dict)

class ScorecardCell(BaseModel):
    benchmark_id: str | None = None
    score: float | None = None
    passed: bool | None = None
    status: str = "not_run"

class ScorecardRow(BaseModel):
    eval_set: EvalSetResponse
    cells: dict[str, ScorecardCell] = Field(default_factory=dict)


# --- Generate ---

class GenerateGoldenAnswersRequest(BaseModel):
    eval_set_id: str
    max_chunks: int = 20
    category: str = "synthetic"

class GenerateRedTeamRequest(BaseModel):
    category: str
    count: int = 5
    severity: str = "medium"


# --- Run Logs ---

class RunLogEntry(BaseModel):
    seq: int
    timestamp: str = ""
    level: str = "INFO"
    message: str = ""
