"use client";

import { useId } from "react";
import type { AgentDecision, DecisionAction } from "@shared/contracts";

/**
 * E5-T4 — Decision card.
 *
 * Presentation-only. Caller owns Accept / Override side effects.
 * Action chip colors mirror the briefing palette
 * (docs/fgf-sentinel-briefing.html §:root tokens).
 *
 * Tested against NVDA:
 *  - Each card is announced as an article labelled by its hidden h2,
 *    so the `2` key jumps card-to-card.
 *  - Agent chain arrows are aria-hidden; an aria-label gives a clean
 *    comma-separated read-out.
 */

export interface ActionMeta {
  label: string;
  chipClass: string;
}

export const ACTION_META: Record<DecisionAction, ActionMeta> = {
  continue: {
    label: "Continue",
    chipClass: "bg-green-50 text-green-700 border-green-300",
  },
  route_b_grade: {
    label: "Route to B-grade",
    chipClass: "bg-green-50 text-green-700 border-green-300",
  },
  repack: {
    label: "Repack",
    chipClass: "bg-amber-50 text-amber-700 border-amber-300",
  },
  warn: {
    label: "Warn",
    chipClass: "bg-amber-50 text-amber-700 border-amber-300",
  },
  extend_run: {
    label: "Extend run",
    chipClass: "bg-blue-50 text-blue-700 border-blue-300",
  },
  escalate: {
    label: "Escalate",
    chipClass: "bg-amber-50 text-amber-700 border-amber-300",
  },
  scrap: {
    label: "Scrap",
    chipClass: "bg-red-50 text-red-700 border-red-300",
  },
};

function formatUsd(value: number): string {
  const sign = value < 0 ? "−" : "";
  return `${sign}$${Math.abs(value).toFixed(2)}`;
}

function formatDelta(value: number): string {
  if (value === 0) return "no recovery delta";
  const sign = value > 0 ? "+" : "−";
  return `${sign}$${Math.abs(value).toFixed(2)} vs discard`;
}

export interface DecisionCardProps {
  decision: AgentDecision;
  onAccept: (decision: AgentDecision) => void;
  onOverride: (decision: AgentDecision) => void;
}

export function DecisionCard({
  decision,
  onAccept,
  onOverride,
}: DecisionCardProps) {
  const meta = ACTION_META[decision.action];
  const confidencePct = Math.round(decision.confidence * 100);
  const acceptDisabled = decision.escalated;
  const headingId = useId();

  const chainLabel = decision.agent_chain.join(", ");

  return (
    <article
      className="bg-card border border-line rounded-md p-6 flex flex-col gap-5 shadow-[0_1px_0_rgba(0,0,0,0.02)] transition-colors focus-within:border-ink focus-within:shadow-[0_2px_8px_rgba(0,0,0,0.06)]"
      aria-labelledby={headingId}
    >
      <h2 id={headingId} className="sr-only">
        {meta.label} decision for {decision.event_id}, {confidencePct}%
        confidence
      </h2>
      <header className="flex items-center justify-between gap-3">
        <span
          className={`inline-flex items-center px-2.5 py-1 text-[11px] font-mono uppercase tracking-wider border rounded-sm ${meta.chipClass}`}
        >
          {meta.label}
        </span>
        <span className="text-[11px] font-mono uppercase tracking-wider text-muted">
          {confidencePct}% confident
        </span>
      </header>

      <div className="flex items-baseline gap-4 flex-wrap">
        <span className="font-display text-3xl text-ink tabular-nums leading-none">
          {formatUsd(decision.recovery_value_usd)}
        </span>
        <span className="text-sm text-muted font-mono tabular-nums">
          {formatDelta(decision.vs_discard_delta_usd)}
        </span>
      </div>

      <p className="text-[15px] text-ink/90 leading-relaxed line-clamp-3">
        {decision.reasoning}
      </p>

      <div
        className="text-[11px] font-mono uppercase tracking-wider text-muted"
        aria-label={`Agent chain: ${chainLabel}`}
      >
        <span aria-hidden="true">{decision.agent_chain.join(" → ")}</span>
      </div>

      <footer className="flex items-center justify-between gap-3 pt-4 border-t border-line">
        <span className="text-[11px] font-mono text-muted">
          {decision.event_id}
        </span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => onOverride(decision)}
            className="px-3 py-1.5 text-sm border border-line-strong text-ink hover:bg-bg-subtle rounded-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink focus-visible:ring-offset-2 focus-visible:ring-offset-card"
          >
            Override
          </button>
          <button
            type="button"
            onClick={() => onAccept(decision)}
            disabled={acceptDisabled}
            aria-disabled={acceptDisabled}
            className="px-4 py-1.5 text-sm bg-ink text-bg rounded-sm transition-colors hover:bg-ink/85 disabled:bg-muted-softer disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink focus-visible:ring-offset-2 focus-visible:ring-offset-card"
          >
            {acceptDisabled ? "Awaiting human" : "Accept"}
          </button>
        </div>
      </footer>
    </article>
  );
}
