import type { SSEEvent } from "./types";

export async function* parseSSE(
  response: Response,
): AsyncGenerator<SSEEvent, void, unknown> {
  const reader = response.body?.getReader();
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
      const trimmed = line.trim();
      if (!trimmed || !trimmed.startsWith("data: ")) continue;
      const data = trimmed.slice(6);
      try {
        const event: SSEEvent = JSON.parse(data);
        yield event;
      } catch {
        // skip malformed lines
      }
    }
  }

  // process remaining buffer
  if (buffer.trim().startsWith("data: ")) {
    try {
      const event: SSEEvent = JSON.parse(buffer.trim().slice(6));
      yield event;
    } catch {
      // skip
    }
  }
}
