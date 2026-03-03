import { AgentStepEvent, IntakeSessionResponse } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8002";

export type IntakeSSEEvent =
  | { type: "step"; data: AgentStepEvent }
  | { type: "done"; data: IntakeSessionResponse }
  | { type: "error"; data: { error: string } };

async function* parseSSE(response: Response): AsyncGenerator<IntakeSSEEvent> {
  const reader = response.body!.getReader();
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
          yield JSON.parse(line.slice(6));
        } catch {
          // skip malformed
        }
      }
    }
  }
}

export async function* intakeStartStream(
  token: string,
  statement: string,
  vertical: string = "autotrader"
): AsyncGenerator<IntakeSSEEvent> {
  const res = await fetch(`${API_URL}/agent/intake/start/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ statement, vertical }),
  });
  if (!res.ok) throw new Error(await res.text());
  yield* parseSSE(res);
}

export async function* intakeAnswerStream(
  token: string,
  sessionId: string,
  response: string
): AsyncGenerator<IntakeSSEEvent> {
  const res = await fetch(`${API_URL}/agent/intake/${sessionId}/answer/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ response }),
  });
  if (!res.ok) throw new Error(await res.text());
  yield* parseSSE(res);
}

export async function intakeStart(
  token: string,
  statement: string,
  vertical: string = "autotrader"
): Promise<IntakeSessionResponse> {
  const res = await fetch(`${API_URL}/agent/intake/start`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ statement, vertical }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function intakeAnswer(
  token: string,
  sessionId: string,
  response: string
): Promise<IntakeSessionResponse> {
  const res = await fetch(`${API_URL}/agent/intake/${sessionId}/answer`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ response }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function intakeSchedule(
  token: string,
  sessionId: string,
  slotId: string,
  contact: { name?: string; phone?: string; email?: string } = {}
): Promise<IntakeSessionResponse> {
  const res = await fetch(`${API_URL}/agent/intake/${sessionId}/schedule`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({
      slot_id: slotId,
      contact_name: contact.name || "",
      contact_phone: contact.phone || "",
      contact_email: contact.email || "",
    }),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function intakeGetSession(
  token: string,
  sessionId: string
): Promise<IntakeSessionResponse> {
  const res = await fetch(`${API_URL}/agent/intake/${sessionId}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
