import type { DefectEvent } from "@shared/contracts";

/**
 * E5-T3 — Client for `/agent/process-defect/stream`.
 *
 * Parses SSE blocks (`event:` + `data:`) from the fetch body and invokes
 * callbacks per event type. AbortSignal cancels an in-flight stream.
 */

export type ProcessDefectEventType =
  | "agent_thinking"
  | "tool_call_start"
  | "tool_call_result"
  | "decision_made"
  | "batch_updated"
  | "recovery_proposed"
  | "draft_ready"
  | "done"
  | "error";

export interface ProcessDefectSseEvent {
  type: ProcessDefectEventType;
  data: unknown;
}

function apiUrl(): string {
  return process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
}

async function* parseSseBlocks(
  body: ReadableStream<Uint8Array>,
): AsyncGenerator<{ event: string; data: string }> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() ?? "";

    for (const block of blocks) {
      if (!block.trim()) continue;
      let event = "message";
      let data = "";
      for (const line of block.split("\n")) {
        if (line.startsWith("event:")) event = line.slice(6).trim();
        else if (line.startsWith("data:")) data = line.slice(5).trim();
      }
      if (data) yield { event, data };
    }
  }
}

export async function streamProcessDefect(
  defect: DefectEvent,
  onEvent: (evt: ProcessDefectSseEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(`${apiUrl()}/agent/process-defect/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(defect),
    signal,
  });

  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  if (!res.body) {
    throw new Error("No response body");
  }

  for await (const block of parseSseBlocks(res.body)) {
    let data: unknown;
    try {
      data = JSON.parse(block.data);
    } catch {
      data = { raw: block.data };
    }
    onEvent({
      type: block.event as ProcessDefectEventType,
      data,
    });
  }
}
