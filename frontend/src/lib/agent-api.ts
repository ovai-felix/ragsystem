import type {
  AgentQueryRequest,
  AgentQueryResponse,
  AgentSSEEvent,
} from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8002";

function getHeaders(token: string): HeadersInit {
  return {
    "Content-Type": "application/json",
    Authorization: `Bearer ${token}`,
  };
}

export async function agentQuery(
  token: string,
  req: AgentQueryRequest,
): Promise<AgentQueryResponse> {
  const res = await fetch(`${API_URL}/agent/query`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify(req),
  });
  if (!res.ok) {
    throw new Error(`Agent query failed: ${res.status}`);
  }
  return res.json();
}

export async function agentQueryStream(
  token: string,
  req: AgentQueryRequest,
  onEvent: (event: AgentSSEEvent) => void,
  onDone?: () => void,
): Promise<void> {
  const res = await fetch(`${API_URL}/agent/query/stream`, {
    method: "POST",
    headers: getHeaders(token),
    body: JSON.stringify(req),
  });

  if (!res.ok) {
    throw new Error(`Agent stream failed: ${res.status}`);
  }

  const reader = res.body?.getReader();
  if (!reader) throw new Error("No response body");

  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      if (line.startsWith("data: ")) {
        try {
          const event: AgentSSEEvent = JSON.parse(line.slice(6));
          onEvent(event);
        } catch {
          // skip malformed events
        }
      }
    }
  }

  onDone?.();
}

export async function agentConfirm(
  token: string,
  agentId: string,
  approved: boolean,
): Promise<{ agent_id: string; resolved: boolean; approved: boolean }> {
  const res = await fetch(`${API_URL}/agent/confirm/${agentId}?approved=${approved}`, {
    method: "POST",
    headers: getHeaders(token),
  });
  if (!res.ok) {
    throw new Error(`Agent confirm failed: ${res.status}`);
  }
  return res.json();
}
