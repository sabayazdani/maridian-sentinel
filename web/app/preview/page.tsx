"use client";

import { useState } from "react";
import type { AgentDecision } from "@shared/contracts";
import { ACTION_META, DecisionCard } from "@/components/DecisionCard";
import { OverrideModal } from "@/components/OverrideModal";
import { MOCK_DECISIONS } from "./_mocks";

/**
 * E5-T4 — Internal preview surface for the DecisionCard component.
 *
 * Not linked from the main nav. Reachable only at /preview.
 * Will be deleted (or repurposed for component QA) once the live
 * decision stream lands in E5-T2.
 */

type ToastKind = "accept" | "override";
interface Toast {
  id: number;
  kind: ToastKind;
  text: string;
}

export default function PreviewPage() {
  const [activeDecision, setActiveDecision] = useState<AgentDecision | null>(
    null,
  );
  const [toasts, setToasts] = useState<Toast[]>([]);

  function pushToast(kind: ToastKind, text: string) {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, kind, text }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3500);
  }

  function handleAccept(decision: AgentDecision) {
    pushToast(
      "accept",
      `Accepted ${ACTION_META[decision.action].label} for ${decision.event_id}`,
    );
  }

  function handleOverrideRequest(decision: AgentDecision) {
    setActiveDecision(decision);
  }

  function handleOverrideSubmit(decision: AgentDecision, reason: string) {
    pushToast(
      "override",
      `Override saved for ${decision.event_id}: "${reason.slice(0, 60)}${reason.length > 60 ? "…" : ""}"`,
    );
    setActiveDecision(null);
  }

  return (
    <main className="mx-auto max-w-6xl px-6 py-16">
      <header className="mb-12 flex flex-col gap-3 max-w-2xl">
        <span className="text-[11px] font-mono uppercase tracking-wider text-accent">
          Internal · E5-T4 component preview
        </span>
        <h1 className="font-display text-4xl text-ink leading-tight">
          Decision card{" "}
          <span className="italic text-accent">— every variant</span>
        </h1>
        <p className="text-[15px] text-muted leading-relaxed">
          One card per <code className="font-mono">DecisionAction</code> from{" "}
          <code className="font-mono">shared/contracts.ts</code>. Accept fires a
          toast; Override opens the modal with the decision attached. Wire to
          live SSE in E5-T2 — delete this page or move it under{" "}
          <code className="font-mono">/internal/preview</code> when that lands.
        </p>
      </header>

      <ul
        role="list"
        aria-label={`Decision card variants (${MOCK_DECISIONS.length})`}
        className="grid gap-6 grid-cols-1 lg:grid-cols-2 list-none p-0 m-0"
      >
        {MOCK_DECISIONS.map((decision) => (
          <li key={decision.event_id}>
            <DecisionCard
              decision={decision}
              onAccept={handleAccept}
              onOverride={handleOverrideRequest}
            />
          </li>
        ))}
      </ul>

      <OverrideModal
        open={activeDecision !== null}
        decision={activeDecision}
        onClose={() => setActiveDecision(null)}
        onSubmit={handleOverrideSubmit}
      />

      <div
        aria-live="polite"
        className="fixed bottom-6 right-6 z-40 flex flex-col gap-2 max-w-sm"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            className={`px-4 py-3 rounded-sm text-sm border shadow-[0_4px_16px_rgba(0,0,0,0.08)] ${
              toast.kind === "accept"
                ? "bg-green-50 text-green-700 border-green-300"
                : "bg-accent-soft text-accent border-accent/40"
            }`}
          >
            {toast.text}
          </div>
        ))}
      </div>
    </main>
  );
}
