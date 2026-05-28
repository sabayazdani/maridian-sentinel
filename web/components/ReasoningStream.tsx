"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import type { DefectEvent } from "@shared/contracts";
import {
  streamProcessDefect,
  type ProcessDefectSseEvent,
} from "@/lib/processDefectStream";

/**
 * E5-T3 — Live agent reasoning stream.
 *
 * Subscribes to `/agent/process-defect/stream` when `defect` + `runKey`
 * change (typically after the simulator fires). Renders tool-call rows with
 * timestamp, mono tool name, args/result, and right-aligned latency.
 * Auto-scrolls unless the user hovers the log (pause on hover).
 *
 * Tested against NVDA:
 *  - Section labelled by visible h2.
 *  - Each row exposes a concise aria-label (time + tool + detail + latency).
 *  - Stream container is a `<ul role="log">` with polite live region.
 *  - Errors use `role="alert"`.
 */

const LOG_MAX_HEIGHT = "max-h-[320px]";

type ReasoningRowKind =
  | "thinking"
  | "tool_start"
  | "tool_result"
  | "decision"
  | "batch"
  | "recovery"
  | "draft"
  | "error"
  | "done";

interface ReasoningRow {
  id: string;
  kind: ReasoningRowKind;
  timestamp: number;
  tool: string;
  detail: string;
  latencyMs?: number;
}

interface RowMeta {
  prefix: string;
  rowClass: string;
  detailClass: string;
}

const ROW_META: Record<ReasoningRowKind, RowMeta> = {
  thinking: {
    prefix: "…",
    rowClass: "text-muted-soft",
    detailClass: "italic text-muted-soft",
  },
  tool_start: {
    prefix: "→",
    rowClass: "text-muted",
    detailClass: "text-muted",
  },
  tool_result: {
    prefix: "←",
    rowClass: "text-ink",
    detailClass: "text-ink",
  },
  decision: {
    prefix: "✓",
    rowClass: "text-green-700",
    detailClass: "text-green-700",
  },
  batch: {
    prefix: "◆",
    rowClass: "text-blue-700",
    detailClass: "text-blue-700",
  },
  recovery: {
    prefix: "⚡",
    rowClass: "text-amber-700",
    detailClass: "text-amber-700",
  },
  draft: {
    prefix: "✉",
    rowClass: "text-amber-700",
    detailClass: "text-amber-700",
  },
  error: {
    prefix: "!",
    rowClass: "text-red-700",
    detailClass: "text-red-700",
  },
  done: {
    prefix: "●",
    rowClass: "text-muted",
    detailClass: "text-muted",
  },
};

let rowCounter = 0;

function nextRowId(): string {
  rowCounter += 1;
  return `row_${rowCounter}`;
}

function formatClock(ms: number): string {
  const d = new Date(ms);
  const h = d.getHours().toString().padStart(2, "0");
  const m = d.getMinutes().toString().padStart(2, "0");
  const s = d.getSeconds().toString().padStart(2, "0");
  const frac = (d.getMilliseconds() / 1000).toFixed(3).slice(1);
  return `${h}:${m}:${s}${frac}`;
}

function compactJson(value: unknown, maxLen = 120): string {
  let text: string;
  try {
    text = JSON.stringify(value);
  } catch {
    text = String(value);
  }
  if (text.length <= maxLen) return text;
  return `${text.slice(0, maxLen - 1)}…`;
}

function asRecord(data: unknown): Record<string, unknown> {
  if (data && typeof data === "object" && !Array.isArray(data)) {
    return data as Record<string, unknown>;
  }
  return {};
}

function rowAriaLabel(row: ReasoningRow): string {
  const latency =
    row.latencyMs != null ? `, ${row.latencyMs} milliseconds` : "";
  return `${formatClock(row.timestamp)}, ${row.tool}, ${row.detail}${latency}`;
}

function sseToRow(evt: ProcessDefectSseEvent): ReasoningRow | null {
  const ts = Date.now();
  const d = asRecord(evt.data);
  switch (evt.type) {
    case "agent_thinking": {
      const agent = String(d.agent ?? "agent");
      const text = String(d.text ?? "").trim();
      if (!text) return null;
      const snippet = text.length > 120 ? `${text.slice(0, 119)}…` : text;
      return {
        id: nextRowId(),
        kind: "thinking",
        timestamp: ts,
        tool: agent,
        detail: snippet,
      };
    }
    case "tool_call_start":
      return {
        id: nextRowId(),
        kind: "tool_start",
        timestamp: ts,
        tool: String(d.tool ?? "tool"),
        detail: compactJson(d.args ?? {}),
      };
    case "tool_call_result":
      return {
        id: nextRowId(),
        kind: "tool_result",
        timestamp: ts,
        tool: String(d.tool ?? "tool"),
        detail: compactJson(d.result ?? {}),
        latencyMs:
          typeof d.latency_ms === "number" ? d.latency_ms : undefined,
      };
    case "decision_made": {
      const action = String(d.action ?? "decision");
      const conf =
        typeof d.confidence === "number"
          ? ` · ${Math.round(d.confidence * 100)}% conf`
          : "";
      return {
        id: nextRowId(),
        kind: "decision",
        timestamp: ts,
        tool: "decision",
        detail: `${action}${conf}`,
      };
    }
    case "batch_updated": {
      const pct =
        typeof d.fulfillment_pct === "number"
          ? `${d.fulfillment_pct}% fulfillment`
          : "batch updated";
      const breached = d.breached ? " · SLA breached" : "";
      return {
        id: nextRowId(),
        kind: "batch",
        timestamp: ts,
        tool: "batch_tracker",
        detail: `${pct}${breached}`,
      };
    }
    case "recovery_proposed": {
      const count = Array.isArray(evt.data) ? evt.data.length : 0;
      return {
        id: nextRowId(),
        kind: "recovery",
        timestamp: ts,
        tool: "recovery_planner",
        detail: `${count} recovery proposal${count === 1 ? "" : "s"}`,
      };
    }
    case "draft_ready": {
      const subject =
        typeof d.subject === "string" ? d.subject : "Customer draft ready";
      return {
        id: nextRowId(),
        kind: "draft",
        timestamp: ts,
        tool: "draft_update",
        detail: subject,
      };
    }
    case "error":
      return {
        id: nextRowId(),
        kind: "error",
        timestamp: ts,
        tool: "error",
        detail: String(d.message ?? "Unknown error"),
      };
    case "done":
      return {
        id: nextRowId(),
        kind: "done",
        timestamp: ts,
        tool: "pipeline",
        detail: "Pipeline complete",
      };
    default:
      return null;
  }
}

function statusMeta(
  idle: boolean,
  streaming: boolean,
  complete: boolean,
): { label: string; chipClass: string } {
  if (idle) {
    return {
      label: "Idle",
      chipClass: "bg-bg-subtle text-muted border-line",
    };
  }
  if (streaming) {
    return {
      label: "Streaming",
      chipClass: "bg-accent-soft text-accent border-accent/20",
    };
  }
  if (complete) {
    return {
      label: "Complete",
      chipClass: "bg-green-50 text-green-700 border-green-300",
    };
  }
  return {
    label: "Waiting",
    chipClass: "bg-amber-50 text-amber-700 border-amber-300",
  };
}

export interface ReasoningStreamProps {
  defect: DefectEvent | null;
  /** Increment to restart the stream for the same defect. */
  runKey: number;
}

export function ReasoningStream({ defect, runKey }: ReasoningStreamProps) {
  const listId = useId();
  const scrollRef = useRef<HTMLUListElement>(null);
  const [rows, setRows] = useState<ReasoningRow[]>([]);
  const [streaming, setStreaming] = useState(false);
  const [paused, setPaused] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [canScrollUp, setCanScrollUp] = useState(false);
  const [canScrollDown, setCanScrollDown] = useState(false);

  const updateScrollIndicators = useCallback(() => {
    const el = scrollRef.current;
    if (!el) return;
    const { scrollTop, scrollHeight, clientHeight } = el;
    setCanScrollUp(scrollTop > 2);
    setCanScrollDown(scrollTop + clientHeight < scrollHeight - 2);
  }, []);

  useEffect(() => {
    if (!defect) return;

    const controller = new AbortController();
    setRows([]);
    setError(null);
    setStreaming(true);
    setPaused(false);

    streamProcessDefect(
      defect,
      (evt) => {
        const row = sseToRow(evt);
        if (row) setRows((prev) => [...prev, row]);
        if (evt.type === "error") {
          setError(String(asRecord(evt.data).message ?? "Stream error"));
        }
        if (evt.type === "done" || evt.type === "error") {
          setStreaming(false);
        }
      },
      controller.signal,
    ).catch((e) => {
      if ((e as Error).name === "AbortError") return;
      setError(String(e));
      setStreaming(false);
    });

    return () => controller.abort();
  }, [defect, runKey]);

  useEffect(() => {
    updateScrollIndicators();
  }, [rows.length, updateScrollIndicators]);

  useEffect(() => {
    if (paused || rows.length === 0) return;
    const el = scrollRef.current;
    if (!el) return;
    el.scrollTop = el.scrollHeight;
    updateScrollIndicators();
  }, [rows.length, paused, updateScrollIndicators]);

  const idle = !defect;
  const complete = Boolean(
    defect && !streaming && rows.length > 0 && !error,
  );
  const status = statusMeta(idle, streaming, complete);

  return (
    <section
      className="bg-card border border-line rounded-md p-6 flex flex-col gap-4 shadow-[0_1px_0_rgba(0,0,0,0.02)]"
      aria-labelledby={`${listId}-heading`}
    >
      <header className="flex items-start justify-between gap-4 flex-wrap">
        <div className="flex flex-col gap-1 min-w-0">
          <span className="text-[11px] font-mono uppercase tracking-wider text-accent">
            E5-T3 · Agent reasoning
          </span>
          <h2
            id={`${listId}-heading`}
            className="font-display text-2xl text-ink leading-tight"
          >
            Live reasoning stream
          </h2>
          <p className="text-[14px] text-muted leading-relaxed max-w-md">
            Tool calls stream live from the orchestrator. Simulate a defect
            above to start.
          </p>
        </div>
        <span
          role="status"
          aria-live="polite"
          className={`inline-flex items-center gap-1.5 px-2 py-0.5 text-[10px] font-mono uppercase tracking-wider border rounded-sm shrink-0 ${status.chipClass}`}
        >
          {streaming && (
            <span
              aria-hidden="true"
              className="inline-block h-1.5 w-1.5 rounded-full bg-accent animate-pulse"
            />
          )}
          {status.label}
        </span>
      </header>

      {defect && (
        <p className="text-[12px] font-mono text-muted">
          {defect.event_id} · {defect.defect_class} · {defect.line}
        </p>
      )}

      {error && (
        <div
          role="alert"
          className="text-[13px] text-red-700 bg-red-50 border border-red-300 rounded-sm px-3 py-2"
        >
          {error}
        </div>
      )}

      {idle ? (
        <p className="text-[14px] text-muted italic">
          Simulate a defect above to watch the agent pipeline.
        </p>
      ) : rows.length === 0 && streaming ? (
        <div className="flex flex-col gap-2">
          <span className="text-[11px] font-mono uppercase tracking-wider text-muted">
            Tool trace
          </span>
          <div
            aria-hidden="true"
            className="border border-line rounded-sm bg-bg-subtle px-3 py-6 flex flex-col gap-2"
          >
            {[0, 1, 2].map((i) => (
              <div
                key={i}
                className="h-3 rounded-sm bg-line animate-pulse"
                style={{ width: `${70 - i * 12}%` }}
              />
            ))}
          </div>
          <p className="sr-only">Connecting to agent stream.</p>
        </div>
      ) : (
        <div className="flex flex-col gap-2">
          <span className="text-[11px] font-mono uppercase tracking-wider text-muted">
            Tool trace · {rows.length} event{rows.length === 1 ? "" : "s"}
            {paused ? " · scroll paused" : ""}
          </span>
          <div className="relative">
            <ul
              ref={scrollRef}
              id={listId}
              role="log"
              aria-live="polite"
              aria-relevant="additions"
              aria-label="Agent reasoning stream"
              onScroll={updateScrollIndicators}
              onMouseEnter={() => setPaused(true)}
              onMouseLeave={() => setPaused(false)}
              onFocus={() => setPaused(true)}
              onBlur={(e) => {
                if (!e.currentTarget.contains(e.relatedTarget as Node | null)) {
                  setPaused(false);
                }
              }}
              tabIndex={0}
              className={`flex flex-col gap-0 list-none p-0 m-0 ${LOG_MAX_HEIGHT} overflow-y-auto border border-line rounded-sm bg-bg-subtle focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink focus-visible:ring-offset-2 focus-visible:ring-offset-card`}
            >
              {rows.map((row) => {
                const meta = ROW_META[row.kind];
                return (
                  <li
                    key={row.id}
                    aria-label={rowAriaLabel(row)}
                    className={`grid grid-cols-[4.75rem_minmax(5.5rem,7rem)_1fr_auto] items-start gap-x-3 px-3 py-2 border-b border-line last:border-b-0 text-[13px] leading-snug ${meta.rowClass}`}
                  >
                    <span className="font-mono text-[11px] text-muted tabular-nums pt-px">
                      {formatClock(row.timestamp)}
                    </span>
                    <span className="font-mono text-[12px] text-ink truncate pt-px">
                      {row.tool}
                    </span>
                    <span
                      className={`font-mono text-[12px] break-all min-w-0 pt-px ${meta.detailClass}`}
                    >
                      <span aria-hidden="true" className="mr-1 opacity-70">
                        {meta.prefix}
                      </span>
                      {row.detail}
                    </span>
                    <span className="font-mono text-[11px] text-muted tabular-nums whitespace-nowrap text-right pt-px min-w-[3.5rem]">
                      {row.latencyMs != null ? `${row.latencyMs} ms` : ""}
                    </span>
                  </li>
                );
              })}
            </ul>
            <div
              aria-hidden="true"
              className={`pointer-events-none absolute top-0 inset-x-0 h-6 bg-gradient-to-b from-bg-subtle to-transparent rounded-t-sm transition-opacity duration-150 ${canScrollUp ? "opacity-100" : "opacity-0"}`}
            />
            <div
              aria-hidden="true"
              className={`pointer-events-none absolute bottom-0 inset-x-0 h-6 bg-gradient-to-t from-bg-subtle to-transparent rounded-b-sm transition-opacity duration-150 ${canScrollDown ? "opacity-100" : "opacity-0"}`}
            />
          </div>
        </div>
      )}
    </section>
  );
}
