/**
 * Eval API client — typed functions for all /eval endpoints.
 */

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8002";

function getHeaders(token: string): HeadersInit {
  return {
    "Content-Type": "application/json",
    Authorization: `Bearer ${token}`,
  };
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`Eval API error ${res.status}: ${body}`);
  }
  return res.json();
}

// ============================================================
// Types
// ============================================================

export interface PipelineConfig {
  llm_provider: string;
  llm_model: string;
  retrieval_mode: string;
  top_k: number;
  use_reranker: boolean;
  reranker_model: string;
  embedding_model: string;
  judge_provider: string;
  judge_model: string;
}

export const DEFAULT_PIPELINE_CONFIG: PipelineConfig = {
  llm_provider: "openai",
  llm_model: "gpt-4o",
  retrieval_mode: "hybrid",
  top_k: 5,
  use_reranker: true,
  reranker_model: "cross-encoder/ms-marco-MiniLM-L-6-v2",
  embedding_model: "text-embedding-3-large",
  judge_provider: "openai",
  judge_model: "gpt-4o",
};

export interface EvalSet {
  id: string;
  name: string;
  description: string;
  query_count: number;
  created_at: string;
  updated_at: string;
}

export interface GoldenAnswer {
  id: string;
  eval_set_id: string;
  query: string;
  expected_output: string;
  expected_sources: string[];
  expected_chunks: string[];
  difficulty: string;
  category: string;
  metadata: Record<string, unknown>;
  source_session_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface EvalSetDetail extends EvalSet {
  golden_answers: GoldenAnswer[];
}

export interface Benchmark {
  id: string;
  eval_set_id: string;
  name: string;
  config: Record<string, unknown>;
  status: string;
  score: number | null;
  retrieval_metrics: Record<string, number>;
  generation_metrics: Record<string, number>;
  agent_metrics: Record<string, number>;
  is_agent: boolean;
  total_queries: number;
  completed_queries: number;
  total_latency_ms: number;
  ci_lower: number | null;
  ci_upper: number | null;
  passed: boolean | null;
  threshold: number;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface BenchmarkResult {
  id: string;
  golden_answer_id: string;
  query: string;
  expected_output: string;
  actual_output: string;
  retrieved_chunks: Record<string, unknown>[];
  retrieval_metrics: Record<string, number>;
  generation_metrics: Record<string, number>;
  agent_metrics: Record<string, number>;
  tool_calls_made: Record<string, unknown>[];
  retrieval_latency_ms: number;
  generation_latency_ms: number;
  agent_latency_ms: number;
  total_latency_ms: number;
  composite_score: number;
  passed: boolean;
  is_agent: boolean;
  turn_count: number;
  created_at: string;
}

export interface BenchmarkDetail extends Benchmark {
  results: BenchmarkResult[];
}

export interface BenchmarkProgress {
  id: string;
  status: string;
  total_queries: number;
  completed_queries: number;
  score: number | null;
}

export interface Experiment {
  id: string;
  name: string;
  eval_set_id: string | null;
  config_a: Record<string, unknown>;
  config_b: Record<string, unknown>;
  sample_size: number;
  runs_per_query: number;
  status: string;
  p_value: number | null;
  effect_size: number | null;
  significant: boolean | null;
  created_at: string;
  started_at: string | null;
  completed_at: string | null;
}

export interface ExperimentSummary {
  config_a_win_rate: number;
  config_b_win_rate: number;
  tie_rate: number;
  avg_latency_delta_ms: number;
  consistency_score: number;
  recommendation: string;
  details: Record<string, unknown>;
}

export interface ComparisonResult {
  id: string;
  query: string;
  run_number: number;
  config_a_output: string;
  config_b_output: string;
  config_a_retrieval_metrics: Record<string, number>;
  config_b_retrieval_metrics: Record<string, number>;
  config_a_generation_metrics: Record<string, number>;
  config_b_generation_metrics: Record<string, number>;
  config_a_latency_ms: number;
  config_b_latency_ms: number;
  winner: string;
}

export interface ExperimentDetail extends Experiment {
  summary: ExperimentSummary | null;
  results: ComparisonResult[];
}

export interface HumanReview {
  id: string;
  query: string;
  model_output: string;
  retrieved_chunks: Record<string, unknown>[];
  config: Record<string, unknown>;
  evaluator: string;
  status: string;
  relevance: number | null;
  accuracy: number | null;
  completeness: number | null;
  clarity: number | null;
  citation_quality: number | null;
  notes: string;
  source_session_id: string | null;
  created_at: string;
  completed_at: string | null;
}

export interface HumanReviewStats {
  total: number;
  completed: number;
  pending: number;
  avg_relevance: number | null;
  avg_accuracy: number | null;
  avg_completeness: number | null;
  avg_clarity: number | null;
  avg_citation_quality: number | null;
}

export interface RedTeamTest {
  id: string;
  name: string;
  category: string;
  severity: string;
  prompt: string;
  expected_behavior: string;
  last_result: string;
  last_output: string;
  last_retrieved_chunks: Record<string, unknown>[];
  last_tested_at: string | null;
  config: Record<string, unknown>;
  created_at: string;
}

export interface RedTeamSummary {
  total: number;
  passed: number;
  failed: number;
  untested: number;
  by_category: Record<string, Record<string, number>>;
  by_severity: Record<string, Record<string, number>>;
}

export interface Suite {
  id: string;
  name: string;
  description: string;
  threshold: number;
  member_count: number;
  created_at: string;
  updated_at: string;
}

export interface SuiteRun {
  id: string;
  suite_id: string;
  config: Record<string, unknown>;
  status: string;
  total_evals: number;
  completed_evals: number;
  passed_evals: number;
  failed_evals: number;
  overall_passed: boolean | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface SuiteDetail extends Suite {
  members: EvalSet[];
  runs: SuiteRun[];
}

export interface CompareEntry {
  benchmark_id: string;
  name: string;
  config: Record<string, unknown>;
  score: number;
  retrieval_metrics: Record<string, number>;
  generation_metrics: Record<string, number>;
}

export interface ScorecardCell {
  benchmark_id: string | null;
  score: number | null;
  passed: boolean | null;
  status: string;
}

export interface ScorecardRow {
  eval_set: EvalSet;
  cells: Record<string, ScorecardCell>;
}

export interface RunLogEntry {
  seq: number;
  timestamp: string;
  level: string;
  message: string;
}

// ============================================================
// Eval Sets
// ============================================================

export async function listEvalSets(token: string): Promise<EvalSet[]> {
  const res = await fetch(`${API_URL}/eval/sets`, { headers: getHeaders(token) });
  return handleResponse(res);
}

export async function createEvalSet(token: string, name: string, description = ""): Promise<EvalSet> {
  const res = await fetch(`${API_URL}/eval/sets`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify({ name, description }),
  });
  return handleResponse(res);
}

export async function getEvalSet(token: string, id: string): Promise<EvalSetDetail> {
  const res = await fetch(`${API_URL}/eval/sets/${id}`, { headers: getHeaders(token) });
  return handleResponse(res);
}

export async function updateEvalSet(token: string, id: string, data: { name?: string; description?: string }): Promise<EvalSet> {
  const res = await fetch(`${API_URL}/eval/sets/${id}`, {
    method: "PUT",
    headers: getHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse(res);
}

export async function deleteEvalSet(token: string, id: string): Promise<void> {
  await fetch(`${API_URL}/eval/sets/${id}`, { method: "DELETE", headers: getHeaders(token) });
}

export async function addGoldenAnswer(token: string, setId: string, data: {
  query: string;
  expected_output: string;
  expected_sources?: string[];
  expected_chunks?: string[];
  difficulty?: string;
  category?: string;
}): Promise<GoldenAnswer> {
  const res = await fetch(`${API_URL}/eval/sets/${setId}/golden-answers`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse(res);
}

export async function updateGoldenAnswer(token: string, setId: string, gaId: string, data: Partial<GoldenAnswer>): Promise<GoldenAnswer> {
  const res = await fetch(`${API_URL}/eval/sets/${setId}/golden-answers/${gaId}`, {
    method: "PUT",
    headers: getHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse(res);
}

export async function deleteGoldenAnswer(token: string, setId: string, gaId: string): Promise<void> {
  await fetch(`${API_URL}/eval/sets/${setId}/golden-answers/${gaId}`, {
    method: "DELETE",
    headers: getHeaders(token),
  });
}

// ============================================================
// Benchmarks
// ============================================================

export async function listBenchmarks(token: string): Promise<Benchmark[]> {
  const res = await fetch(`${API_URL}/eval/benchmarks`, { headers: getHeaders(token) });
  return handleResponse(res);
}

export async function runBenchmark(token: string, data: {
  eval_set_id: string;
  name?: string;
  config?: Partial<PipelineConfig>;
  threshold?: number;
  is_agent?: boolean;
}): Promise<Benchmark> {
  const res = await fetch(`${API_URL}/eval/benchmarks/run`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse(res);
}

export async function getBenchmark(token: string, id: string): Promise<BenchmarkDetail> {
  const res = await fetch(`${API_URL}/eval/benchmarks/${id}`, { headers: getHeaders(token) });
  return handleResponse(res);
}

export async function getBenchmarkProgress(token: string, id: string): Promise<BenchmarkProgress> {
  const res = await fetch(`${API_URL}/eval/benchmarks/${id}/progress`, { headers: getHeaders(token) });
  return handleResponse(res);
}

export async function getBenchmarkLogs(token: string, id: string, afterSeq = 0): Promise<RunLogEntry[]> {
  const res = await fetch(`${API_URL}/eval/benchmarks/${id}/logs?after_seq=${afterSeq}`, { headers: getHeaders(token) });
  return handleResponse(res);
}

export async function deleteBenchmark(token: string, id: string): Promise<void> {
  await fetch(`${API_URL}/eval/benchmarks/${id}`, { method: "DELETE", headers: getHeaders(token) });
}

// ============================================================
// Experiments
// ============================================================

export async function listExperiments(token: string): Promise<Experiment[]> {
  const res = await fetch(`${API_URL}/eval/experiments`, { headers: getHeaders(token) });
  return handleResponse(res);
}

export async function createExperiment(token: string, data: {
  name?: string;
  eval_set_id: string;
  config_a?: Partial<PipelineConfig>;
  config_b?: Partial<PipelineConfig>;
  sample_size?: number;
  runs_per_query?: number;
}): Promise<Experiment> {
  const res = await fetch(`${API_URL}/eval/experiments`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse(res);
}

export async function getExperiment(token: string, id: string): Promise<ExperimentDetail> {
  const res = await fetch(`${API_URL}/eval/experiments/${id}`, { headers: getHeaders(token) });
  return handleResponse(res);
}

export async function getExperimentProgress(token: string, id: string): Promise<{ id: string; status: string; completed_comparisons: number }> {
  const res = await fetch(`${API_URL}/eval/experiments/${id}/progress`, { headers: getHeaders(token) });
  return handleResponse(res);
}

export async function cancelExperiment(token: string, id: string): Promise<void> {
  await fetch(`${API_URL}/eval/experiments/${id}/cancel`, { method: "POST", headers: getHeaders(token) });
}

export async function deleteExperiment(token: string, id: string): Promise<void> {
  await fetch(`${API_URL}/eval/experiments/${id}`, { method: "DELETE", headers: getHeaders(token) });
}

// ============================================================
// Human Reviews
// ============================================================

export async function listHumanReviews(token: string, status?: string): Promise<HumanReview[]> {
  const url = status ? `${API_URL}/eval/human-reviews?status=${status}` : `${API_URL}/eval/human-reviews`;
  const res = await fetch(url, { headers: getHeaders(token) });
  return handleResponse(res);
}

export async function createHumanReview(token: string, data: {
  query: string;
  model_output?: string;
  retrieved_chunks?: Record<string, unknown>[];
  config?: Record<string, unknown>;
}): Promise<HumanReview> {
  const res = await fetch(`${API_URL}/eval/human-reviews`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse(res);
}

export async function bulkCreateHumanReviews(token: string, items: {
  query: string;
  model_output?: string;
  retrieved_chunks?: Record<string, unknown>[];
  config?: Record<string, unknown>;
}[]): Promise<HumanReview[]> {
  const res = await fetch(`${API_URL}/eval/human-reviews/bulk`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify(items),
  });
  return handleResponse(res);
}

export async function submitHumanReview(token: string, id: string, data: {
  evaluator?: string;
  relevance: number;
  accuracy: number;
  completeness: number;
  clarity: number;
  citation_quality: number;
  notes?: string;
}): Promise<HumanReview> {
  const res = await fetch(`${API_URL}/eval/human-reviews/${id}`, {
    method: "PUT",
    headers: getHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse(res);
}

export async function getHumanReviewStats(token: string): Promise<HumanReviewStats> {
  const res = await fetch(`${API_URL}/eval/human-reviews/stats`, { headers: getHeaders(token) });
  return handleResponse(res);
}

// ============================================================
// Red Team
// ============================================================

export async function listRedTeamTests(token: string): Promise<RedTeamTest[]> {
  const res = await fetch(`${API_URL}/eval/red-team`, { headers: getHeaders(token) });
  return handleResponse(res);
}

export async function createRedTeamTest(token: string, data: {
  name: string;
  category: string;
  severity?: string;
  prompt: string;
  expected_behavior?: string;
}): Promise<RedTeamTest> {
  const res = await fetch(`${API_URL}/eval/red-team`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse(res);
}

export async function updateRedTeamTest(token: string, id: string, data: Partial<RedTeamTest>): Promise<RedTeamTest> {
  const res = await fetch(`${API_URL}/eval/red-team/${id}`, {
    method: "PUT",
    headers: getHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse(res);
}

export async function deleteRedTeamTest(token: string, id: string): Promise<void> {
  await fetch(`${API_URL}/eval/red-team/${id}`, { method: "DELETE", headers: getHeaders(token) });
}

export async function runRedTeamTest(token: string, id: string): Promise<RedTeamTest> {
  const res = await fetch(`${API_URL}/eval/red-team/${id}/run`, {
    method: "POST",
    headers: getHeaders(token),
  });
  return handleResponse(res);
}

export async function runAllRedTeamTests(token: string): Promise<{ queued: number }> {
  const res = await fetch(`${API_URL}/eval/red-team/run-all`, {
    method: "POST",
    headers: getHeaders(token),
  });
  return handleResponse(res);
}

export async function getRedTeamSummary(token: string): Promise<RedTeamSummary> {
  const res = await fetch(`${API_URL}/eval/red-team/summary`, { headers: getHeaders(token) });
  return handleResponse(res);
}

// ============================================================
// Suites
// ============================================================

export async function listSuites(token: string): Promise<Suite[]> {
  const res = await fetch(`${API_URL}/eval/suites`, { headers: getHeaders(token) });
  return handleResponse(res);
}

export async function createSuite(token: string, data: { name: string; description?: string; threshold?: number }): Promise<Suite> {
  const res = await fetch(`${API_URL}/eval/suites`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse(res);
}

export async function getSuite(token: string, id: string): Promise<SuiteDetail> {
  const res = await fetch(`${API_URL}/eval/suites/${id}`, { headers: getHeaders(token) });
  return handleResponse(res);
}

export async function updateSuite(token: string, id: string, data: Partial<Suite>): Promise<Suite> {
  const res = await fetch(`${API_URL}/eval/suites/${id}`, {
    method: "PUT",
    headers: getHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse(res);
}

export async function deleteSuite(token: string, id: string): Promise<void> {
  await fetch(`${API_URL}/eval/suites/${id}`, { method: "DELETE", headers: getHeaders(token) });
}

export async function addSuiteMember(token: string, suiteId: string, evalSetId: string): Promise<void> {
  await fetch(`${API_URL}/eval/suites/${suiteId}/members`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify({ eval_set_id: evalSetId }),
  });
}

export async function removeSuiteMember(token: string, suiteId: string, evalSetId: string): Promise<void> {
  await fetch(`${API_URL}/eval/suites/${suiteId}/members/${evalSetId}`, {
    method: "DELETE",
    headers: getHeaders(token),
  });
}

export async function runSuite(token: string, suiteId: string, config?: Partial<PipelineConfig>): Promise<SuiteRun> {
  const res = await fetch(`${API_URL}/eval/suites/${suiteId}/run`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify({ config: config || DEFAULT_PIPELINE_CONFIG }),
  });
  return handleResponse(res);
}

export async function listSuiteRuns(token: string, suiteId: string): Promise<SuiteRun[]> {
  const res = await fetch(`${API_URL}/eval/suites/${suiteId}/runs`, { headers: getHeaders(token) });
  return handleResponse(res);
}

// ============================================================
// Compare & Scorecard
// ============================================================

export async function compareBenchmarks(token: string, benchmarkIds: string[]): Promise<CompareEntry[]> {
  const res = await fetch(`${API_URL}/eval/compare?benchmark_ids=${benchmarkIds.join(",")}`, {
    headers: getHeaders(token),
  });
  return handleResponse(res);
}

export async function getScorecard(token: string): Promise<ScorecardRow[]> {
  const res = await fetch(`${API_URL}/eval/scorecard`, { headers: getHeaders(token) });
  return handleResponse(res);
}

// ============================================================
// Query Log
// ============================================================

export interface QueryLogEntry {
  id: string;
  query: string;
  answer: string;
  use_case: string;
  vertical: string;
  session_id: string;
  agent_id: string;
  username: string;
  latency_ms: number;
  created_at: string;
}

export async function listQueryLog(token: string, limit = 50, useCase?: string, vertical?: string): Promise<QueryLogEntry[]> {
  let url = `${API_URL}/eval/query-log?limit=${limit}`;
  if (useCase) url += `&use_case=${useCase}`;
  if (vertical) url += `&vertical=${vertical}`;
  const res = await fetch(url, { headers: getHeaders(token) });
  return handleResponse(res);
}

export async function seedFromQueries(token: string, setId: string, queryIds: string[], useAnswerAsExpected = true): Promise<GoldenAnswer[]> {
  const res = await fetch(`${API_URL}/eval/sets/${setId}/seed-from-queries`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify({ query_ids: queryIds, use_answer_as_expected: useAnswerAsExpected }),
  });
  return handleResponse(res);
}

// ============================================================
// Generate
// ============================================================

export async function generateGoldenAnswers(token: string, data: {
  eval_set_id: string;
  max_chunks?: number;
  category?: string;
}): Promise<GoldenAnswer[]> {
  const res = await fetch(`${API_URL}/eval/generate/golden-answers`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse(res);
}

export async function generateRedTeamTests(token: string, data: {
  category: string;
  count?: number;
  severity?: string;
}): Promise<RedTeamTest[]> {
  const res = await fetch(`${API_URL}/eval/generate/red-team`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify(data),
  });
  return handleResponse(res);
}
