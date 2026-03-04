import type {
  Token,
  IngestResponse,
  SourceListItem,
  HealthResponse,
  VoiceInfo,
  STTResponse,
  VoiceUsageSummary,
  PhoneConfig,
  PhoneCallRequest,
  PhoneCallStatus,
} from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8002";
export const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8002";

class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

function getHeaders(token?: string | null): HeadersInit {
  const headers: HeadersInit = { "Content-Type": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = await res.text();
    throw new ApiError(res.status, body);
  }
  return res.json();
}

export async function register(
  username: string,
  password: string,
): Promise<{ message: string }> {
  const res = await fetch(`${API_URL}/auth/register`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  return handleResponse(res);
}

export async function login(
  username: string,
  password: string,
): Promise<Token> {
  const res = await fetch(`${API_URL}/auth/token`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  return handleResponse(res);
}

export function chatStreamFetch(
  query: string,
  sessionId: string,
  token: string,
): Response | Promise<Response> {
  return fetch(`${API_URL}/chat/stream`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify({ query, session_id: sessionId, stream: true }),
  });
}

export async function uploadFile(
  file: File,
  token: string,
  vertical?: string,
): Promise<IngestResponse> {
  const formData = new FormData();
  formData.append("file", file);
  if (vertical) formData.append("vertical", vertical);
  const res = await fetch(`${API_URL}/ingest`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: formData,
  });
  return handleResponse(res);
}

export async function getSources(
  token: string,
  vertical?: string,
): Promise<SourceListItem[]> {
  const url = vertical
    ? `${API_URL}/sources?vertical=${encodeURIComponent(vertical)}`
    : `${API_URL}/sources`;
  const res = await fetch(url, {
    headers: getHeaders(token),
  });
  return handleResponse(res);
}

export async function deleteSource(
  sourcePath: string,
  token: string,
): Promise<void> {
  const res = await fetch(`${API_URL}/sources/${encodeURIComponent(sourcePath)}`, {
    method: "DELETE",
    headers: getHeaders(token),
  });
  if (!res.ok) {
    const body = await res.text();
    throw new ApiError(res.status, body);
  }
}

export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_URL}/health`);
  return handleResponse(res);
}

// --- Voice REST helpers ---

export async function getVoices(token: string): Promise<VoiceInfo[]> {
  const res = await fetch(`${API_URL}/voice/voices`, {
    headers: getHeaders(token),
  });
  return handleResponse(res);
}

export async function getVoiceUsage(token: string): Promise<VoiceUsageSummary> {
  const res = await fetch(`${API_URL}/voice/usage`, {
    headers: getHeaders(token),
  });
  return handleResponse(res);
}

export async function voiceSTT(file: Blob, token: string): Promise<STTResponse> {
  const formData = new FormData();
  formData.append("file", file, "recording.webm");
  const res = await fetch(`${API_URL}/voice/stt`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: formData,
  });
  return handleResponse(res);
}

export async function voiceTTS(
  text: string,
  voiceId: string | null,
  token: string,
): Promise<Response> {
  return fetch(`${API_URL}/voice/tts`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify({ text, voice_id: voiceId }),
  });
}

export async function voiceChat(
  file: Blob,
  sessionId: string,
  voiceId: string | null,
  token: string,
): Promise<Response> {
  const formData = new FormData();
  formData.append("file", file, "recording.webm");
  formData.append("session_id", sessionId);
  if (voiceId) formData.append("voice_id", voiceId);
  return fetch(`${API_URL}/voice/chat`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    body: formData,
  });
}

// --- Phone REST helpers ---

export async function getPhoneConfig(token: string): Promise<PhoneConfig> {
  const res = await fetch(`${API_URL}/phone/config`, {
    headers: getHeaders(token),
  });
  return handleResponse(res);
}

export async function initiateCall(
  req: PhoneCallRequest,
  token: string,
): Promise<{ call_id: string; conversation_id: string; status: string }> {
  const res = await fetch(`${API_URL}/phone/call`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify(req),
  });
  return handleResponse(res);
}

export async function getCallStatus(
  conversationId: string,
  token: string,
): Promise<PhoneCallStatus> {
  const res = await fetch(`${API_URL}/phone/status/${conversationId}`, {
    headers: getHeaders(token),
  });
  return handleResponse(res);
}

export { ApiError };
