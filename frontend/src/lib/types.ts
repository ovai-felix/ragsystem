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
  audioUrl?: string;
}
