"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type {
  DefectClass,
  DefectEvent,
  DefectSeverity,
} from "@shared/contracts";
import { getNextDefect, type DefectSource } from "@/lib/simulator";

/**
 * E5-T2 — Defect simulator panel.
 *
 * Button posts to `/sim/next-defect` (via `lib/simulator`, with mock
 * fallback if the API is unreachable). Each result is
 * pushed onto a small in-memory queue rendered as a list.
 *
 * Tested against NVDA:
 *  - Section labelled by the visible h2.
 *  - Queue is a `<ul role="list">` so list-item navigation works.
 *  - Mock-data banner is a `role="status"` live region.
 *  - Errors are a `role="alert"` live region.
 *  - Button focus-visible ring matches the rest of the FE.
 */

const DEFECT_LABELS: Record<DefectClass, string> = {
  crack: "Crack",
  burn_mark: "Burn mark",
  shape_variance: "Shape variance",
  size_out_of_spec: "Size out of spec",
  contamination: "Contamination",
  missing_topping: "Missing topping",
  underbaked: "Underbaked",
};

interface SeverityMeta {
  label: string;
  chipClass: string;
}

const SEVERITY_META: Record<DefectSeverity, SeverityMeta> = {
  cosmetic: {
    label: "Cosmetic",
    chipClass: "bg-blue-50 text-blue-700 border-blue-300",
  },
  functional: {
    label: "Functional",
    chipClass: "bg-amber-50 text-amber-700 border-amber-300",
  },
  food_safety: {
    label: "Food safety",
    chipClass: "bg-red-50 text-red-700 border-red-300",
  },
};

// Queue swatch when image_url is a text-heavy placeholder (placehold.co).
// Colours come from API severity_hint; monogram from API defect_class.
const SEVERITY_SWATCH: Record<DefectSeverity, string> = {
  cosmetic: "bg-blue-100 border-blue-300 text-blue-800",
  functional: "bg-amber-100 border-amber-300 text-amber-900",
  food_safety: "bg-red-100 border-red-300 text-red-800",
};

function isPlaceholderImage(url: string): boolean {
  try {
    return new URL(url).hostname.includes("placehold.co");
  } catch {
    return true;
  }
}

/** Two-letter hint from defect_class (e.g. burn_mark → BM). */
function defectMonogram(defectClass: string): string {
  const parts = defectClass.split("_").filter(Boolean);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[1][0]).toUpperCase();
  }
  return defectClass.slice(0, 2).toUpperCase();
}

function DefectThumbnail({ defect }: { defect: DefectEvent }) {
  if (!isPlaceholderImage(defect.image_url)) {
    return (
      <img
        src={defect.image_url}
        alt=""
        className="w-10 h-10 rounded-sm object-cover shrink-0 border border-line bg-bg-subtle"
      />
    );
  }

  return (
    <div
      aria-hidden="true"
      title={DEFECT_LABELS[defect.defect_class]}
      className={`w-10 h-10 rounded-sm shrink-0 border flex items-center justify-center text-[11px] font-mono font-semibold tracking-wide ${SEVERITY_SWATCH[defect.severity_hint]}`}
    >
      {defectMonogram(defect.defect_class)}
    </div>
  );
}

// Soft cap so React state doesn't grow forever during a long demo session.
// 50 is plenty — judges click 3–5 times, and operators in real use refresh.
const MAX_QUEUE = 50;
// Scroll container height — chosen so ~6 rows are visible at once.
const QUEUE_MAX_HEIGHT = "max-h-[260px]";

interface QueueEntry {
  defect: DefectEvent;
  source: DefectSource;
  receivedAt: number;
}

function formatRelativeTime(ms: number, now: number): string {
  const s = Math.max(0, Math.floor((now - ms) / 1000));
  if (s < 5) return "just now";
  if (s < 60) return `${s}s ago`;
  const m = Math.floor(s / 60);
  return `${m}m ago`;
}

export interface SimulatorPanelProps {
  /** Fired after a defect is successfully simulated (live or mock). */
  onDefectSimulated?: (defect: DefectEvent) => void;
}

export function SimulatorPanel({ onDefectSimulated }: SimulatorPanelProps) {
  const [queue, setQueue] = useState<QueueEntry[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Re-render the timestamp labels once a second so they stay accurate.
  const [now, setNow] = useState(() => Date.now());
  // Scroll affordance: show top/bottom fade only when content is hidden
  // in that direction. Updates on scroll, resize, and queue change.
  const scrollRef = useRef<HTMLUListElement>(null);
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
    updateScrollIndicators();
  }, [queue.length, updateScrollIndicators]);

  useEffect(() => {
    if (queue.length === 0) return;
    const id = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, [queue.length]);

  const usingMock = queue.length > 0 && queue[0].source === "mock";

  async function handleSimulate() {
    setRunning(true);
    setError(null);
    try {
      const result = await getNextDefect();
      setQueue((prev) =>
        [
          {
            defect: result.defect,
            source: result.source,
            receivedAt: Date.now(),
          },
          ...prev,
        ].slice(0, MAX_QUEUE),
      );
      onDefectSimulated?.(result.defect);
    } catch (e) {
      setError(`Failed to simulate: ${String(e)}`);
    } finally {
      setRunning(false);
    }
  }

  return (
    <section
      className="bg-card border border-line rounded-md p-6 flex flex-col gap-5 shadow-[0_1px_0_rgba(0,0,0,0.02)]"
      aria-labelledby="simulator-heading"
    >
      <header className="flex items-start justify-between gap-4 flex-wrap">
        <div className="flex flex-col gap-1 min-w-0">
          <span className="text-[11px] font-mono uppercase tracking-wider text-accent">
            E5-T2 · Defect simulator
          </span>
          <h2
            id="simulator-heading"
            className="font-display text-2xl text-ink leading-tight"
          >
            Simulate next defect
          </h2>
          <p className="text-[14px] text-muted leading-relaxed max-w-md">
            POSTs to <code className="font-mono">/sim/next-defect</code>. Uses a
            local mock only when the API is unreachable.
          </p>
        </div>
        <button
          type="button"
          onClick={handleSimulate}
          disabled={running}
          className="px-4 py-2 text-sm bg-ink text-bg rounded-sm transition-colors hover:bg-ink/85 disabled:bg-muted-softer disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink focus-visible:ring-offset-2 focus-visible:ring-offset-card"
        >
          {running
            ? "Streaming…"
            : queue.length === 0
              ? "Simulate next defect"
              : "Simulate another"}
        </button>
      </header>

      {usingMock && (
        <div
          role="status"
          className="text-[11px] font-mono uppercase tracking-wider text-amber-700 bg-amber-50 border border-amber-300 rounded-sm px-3 py-2"
        >
          Using mock data — could not reach{" "}
          <code>/sim/next-defect</code>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="text-[13px] text-red-700 bg-red-50 border border-red-300 rounded-sm px-3 py-2"
        >
          {error}
        </div>
      )}

      {queue.length === 0 ? (
        <p className="text-[14px] text-muted italic">
          No defects yet. Press the button to simulate one.
        </p>
      ) : (
        <div className="flex flex-col gap-2">
          <span className="text-[11px] font-mono uppercase tracking-wider text-muted">
            Recent defects · {queue.length}
            {queue.length >= MAX_QUEUE ? ` (capped at ${MAX_QUEUE})` : ""} ·
            newest first
          </span>
          <div className="relative">
            <ul
              ref={scrollRef}
              onScroll={updateScrollIndicators}
              role="list"
              tabIndex={0}
              aria-label={`Recent defects, ${queue.length} item${queue.length === 1 ? "" : "s"}, newest first${queue.length >= MAX_QUEUE ? `, capped at ${MAX_QUEUE}` : ""}. Use arrow keys to scroll.`}
              className={`flex flex-col gap-2 list-none p-0 m-0 ${QUEUE_MAX_HEIGHT} overflow-y-auto focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink focus-visible:ring-offset-2 focus-visible:ring-offset-card rounded-sm`}
            >
              {queue.map((entry) => {
                const sev = SEVERITY_META[entry.defect.severity_hint];
                const label = DEFECT_LABELS[entry.defect.defect_class];
                return (
                  <li
                    key={entry.defect.event_id}
                    className="flex items-center justify-between gap-3 border border-line rounded-sm px-3 py-2"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <DefectThumbnail defect={entry.defect} />
                      <span
                        className={`inline-flex items-center px-2 py-0.5 text-[10px] font-mono uppercase tracking-wider border rounded-sm shrink-0 ${sev.chipClass}`}
                      >
                        {sev.label}
                      </span>
                      <span className="text-[14px] text-ink truncate">
                        {DEFECT_LABELS[entry.defect.defect_class]}
                      </span>
                      <span className="text-[12px] text-muted font-mono shrink-0">
                        {entry.defect.line}
                      </span>
                    </div>
                    <div className="flex items-center gap-3 shrink-0">
                      <span className="text-[11px] text-muted font-mono hidden sm:inline">
                        {entry.defect.event_id}
                      </span>
                      <span className="text-[11px] text-muted font-mono whitespace-nowrap">
                        {formatRelativeTime(entry.receivedAt, now)}
                      </span>
                    </div>
                  </li>
                );
              })}
            </ul>
            <div
              aria-hidden="true"
              className={`pointer-events-none absolute top-0 inset-x-0 h-6 bg-gradient-to-b from-card to-transparent rounded-t-sm transition-opacity duration-150 ${canScrollUp ? "opacity-100" : "opacity-0"}`}
            />
            <div
              aria-hidden="true"
              className={`pointer-events-none absolute bottom-0 inset-x-0 h-6 bg-gradient-to-t from-card to-transparent rounded-b-sm transition-opacity duration-150 ${canScrollDown ? "opacity-100" : "opacity-0"}`}
            />
          </div>
        </div>
      )}
    </section>
  );
}
