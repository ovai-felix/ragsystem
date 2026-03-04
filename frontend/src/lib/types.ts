export interface RetrievedChunk {
  chunk_id: string;
  text: string;
  source_path: string;
  doc_type: string;
  score: number;
  metadata: Record<string, unknown>;
}

export interface Citation {
  source_path: string;
  chunk_id: string;
  snippet: string;
}

export interface QueryRequest {
  query: string;
  top_k?: number;
  stream?: boolean;
  filters?: Record<string, unknown> | null;
  rerank?: boolean;
}

export interface QueryResponse {
  answer: string;
  citations: Citation[];
  retrieved_chunks: RetrievedChunk[];
  timings: Record<string, number>;
}

export interface ChatRequest {
  session_id?: string;
  query: string;
  top_k?: number;
  stream?: boolean;
  filters?: Record<string, unknown> | null;
}

export interface ChatResponse {
  session_id: string;
  answer: string;
  rewritten_query: string | null;
  citations: Citation[];
  retrieved_chunks: RetrievedChunk[];
  timings: Record<string, number>;
  low_confidence: boolean;
}

export interface Token {
  access_token: string;
  token_type: string;
}

export interface IngestResponse {
  filename: string;
  chunks_created: number;
  elapsed_seconds: number;
  warning?: string | null;
}

export interface SourceListItem {
  source_path: string;
  doc_type: string;
  chunk_count: number;
}

export interface HealthResponse {
  status: string;
  chroma: boolean;
  llm_provider: string;
}

// SSE event types
export interface SSESourcesEvent {
  type: "sources";
  citations: Citation[];
  session_id: string;
  rewritten_query: string | null;
  low_confidence: boolean;
}

export interface SSETokenEvent {
  type: "token";
  content: string;
}

export interface SSEDoneEvent {
  type: "done";
}

export type SSEEvent = SSESourcesEvent | SSETokenEvent | SSEDoneEvent;

// Voice types
export interface VoiceInfo {
  voice_id: string;
  name: string;
  provider: string;
  language?: string;
  preview_url?: string;
}

export interface STTResponse {
  text: string;
  language?: string;
  duration_seconds?: number;
  provider: string;
}

export interface VoiceUsageRecord {
  username: string;
  endpoint: string;
  provider: string;
  characters: number;
  audio_seconds: number;
  estimated_cost: number;
  timestamp: string;
}

export interface VoiceUsageSummary {
  username: string;
  total_requests: number;
  total_characters: number;
  total_audio_seconds: number;
  total_estimated_cost: number;
  records: VoiceUsageRecord[];
}

// WebSocket message types
export type WSClientMessage =
  | { type: "audio_start"; session_id: string; voice_id: string }
  | { type: "audio_chunk"; data: string }
  | { type: "audio_end" }
  | { type: "interrupt" }
  | { type: "ping" };

export type WSServerMessage =
  | { type: "transcript"; text: string; is_final: boolean }
  | { type: "audio_chunk"; data: string }
  | { type: "audio_done" }
  | { type: "text_response"; answer: string; citations: Citation[] }
  | { type: "error"; message: string }
  | { type: "pong" };

// Phone call types
export interface PhoneCallRequest {
  phone_number: string;
  voice_id?: string;
  greeting?: string;
  vertical?: string;
}

export interface PhoneCallStatus {
  call_id: string;
  conversation_id: string;
  status: "queued" | "ringing" | "in-progress" | "done" | "failed";
  duration_seconds: number;
  transcript: { role: string; message: string; time_in_call_secs: number }[];
}

export interface PhoneConfig {
  agent_id: string;
  phone_number: string;
  available: boolean;
}

// Vertical types
export type VerticalId =
  | "autotrader"
  | "b2bsales"
  | "bat"
  | "collections"
  | "deanza"
  | "ecommerce"
  | "fieldservices"
  | "government"
  | "hospitality"
  | "insurance"
  | "kaiser"
  | "legal"
  | "zillow";

export const VERTICAL_OPTIONS: { id: VerticalId; display_name: string }[] = [
  { id: "autotrader", display_name: "AutoTrader" },
  { id: "b2bsales", display_name: "B2B Sales" },
  { id: "bat", display_name: "Bring a Trailer" },
  { id: "collections", display_name: "Collections" },
  { id: "deanza", display_name: "De Anza College" },
  { id: "ecommerce", display_name: "E-Commerce" },
  { id: "fieldservices", display_name: "Field Services" },
  { id: "government", display_name: "Government" },
  { id: "hospitality", display_name: "Hospitality" },
  { id: "insurance", display_name: "Insurance" },
  { id: "kaiser", display_name: "Kaiser Permanente" },
  { id: "legal", display_name: "Legal Services" },
  { id: "zillow", display_name: "Zillow" },
];

// Agent types
export interface AgentQueryRequest {
  query: string;
  session_id?: string;
  history?: { role: string; content: string }[];
  max_steps?: number;
  vertical?: string;
}

export interface AgentStepEvent {
  node: string;
  step: number;
  tool?: string;
  tool_args?: Record<string, unknown>;
  reasoning?: string;
  verdict?: string;
  summary?: string;
  error?: string | null;
  latency_ms?: number;
  action?: string;
  awaiting_confirmation?: boolean;
  answer_length?: number;
  use_case?: string;
}

export interface ActivityLogEntry {
  id: string;
  use_case: string;
  step: AgentStepEvent;
  timestamp: string;
}

export interface AgentQueryResponse {
  agent_id: string;
  answer: string;
  steps: AgentStepEvent[];
  step_count: number;
  status: string;
  tokens_total: number;
}

export type AgentSSEEvent =
  | { type: "step"; data: AgentStepEvent }
  | { type: "token"; data: { content: string } }
  | { type: "done"; data: { answer: string; steps: number } }
  | { type: "error"; data: { error: string } }
  | { type: "clarify"; data: { question: string } }
  | { type: "confirmation_required"; data: AgentConfirmation };

export interface AgentConfirmation {
  agent_id: string;
  tool_name: string;
  tool_args: Record<string, unknown>;
  description: string;
}

// Campaign types
export interface Campaign {
  campaign_id: string;
  name: string;
  description: string;
  status: "draft" | "running" | "paused" | "completed" | "cancelled";
  contact_ids: string[];
  completed_count: number;
  total_count: number;
}

export interface CampaignCreateRequest {
  name: string;
  description: string;
  contact_ids: string[];
  script_template: string;
  collection_name: string;
  vertical?: string;
}

// Intake types (UC4)
export interface IntakeProgress {
  current: number;
  total: number;
}

export interface IntakeSessionResponse {
  session_id: string;
  category: string;
  status: string;
  pending_question: string;
  pending_field_id: string;
  answers: Record<string, string>;
  progress: IntakeProgress;
  eligibility_result: string;
  eligibility_reasoning: string;
  appointment_id: string;
  contact_info: Record<string, string>;
  created_at: string;
  steps?: AgentStepEvent[];
}

// After-Hours types (UC5)
export interface CallSummaryResponse {
  call_id: string;
  phone: string;
  intent: string;
  triage_priority: string;
  summary: string;
  resolution: string;
  escalated: boolean;
  crm_logged: boolean;
  timestamp: string;
}

export interface MorningReportResponse {
  report_date: string;
  total_calls: number;
  resolved_count: number;
  captured_count: number;
  escalated_count: number;
  highlights: string[];
  action_items: string[];
  calls: CallSummaryResponse[];
  generated_at: string;
  steps?: AgentStepEvent[];
}

export interface AfterHoursStatus {
  is_after_hours: boolean;
  timezone: string;
  business_hours: {
    start: string;
    end: string;
    weekend_open: boolean;
  };
  escalation_phone: string;
}

// Chat mode
export type ChatMode = "text" | "voice" | "both";

// UI types
export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  citations?: Citation[];
  rewritten_query?: string | null;
  low_confidence?: boolean;
  isStreaming?: boolean;
  isGeneratingAudio?: boolean;
  audioUrl?: string;
  agentSteps?: AgentStepEvent[];
  agentId?: string;
}
