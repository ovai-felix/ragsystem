import { AgentStepEvent, AfterHoursStatus, MorningReportResponse } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8002";

export type AfterHoursSSEEvent =
  | { type: "step"; data: AgentStepEvent }
  | { type: "done"; data: Record<string, unknown> }
  | { type: "error"; data: { error: string } };

export async function* afterHoursCallStream(
  token: string,
  transcript: string,
  phone: string = "",
  vertical: string = "autotrader"
): AsyncGenerator<AfterHoursSSEEvent> {
  const res = await fetch(`${API_URL}/agent/after-hours/call/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ transcript, phone, vertical }),
  });
  if (!res.ok) throw new Error(await res.text());

  const reader = res.body!.getReader();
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

export async function getAfterHoursStatus(
  token: string
): Promise<AfterHoursStatus> {
  const res = await fetch(`${API_URL}/agent/after-hours/status`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export async function getMorningReport(
  token: string,
  date?: string
): Promise<MorningReportResponse> {
  const params = date ? `?date=${date}` : "";
  const res = await fetch(`${API_URL}/agent/morning-report${params}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}
