"use client";

import { useEffect, useId, useRef, useState } from "react";
import type { AgentDecision } from "@shared/contracts";

/**
 * E5-T4 — Override modal.
 *
 * Captures operator rationale when they reject the agent's suggestion.
 * The reason text is required (non-empty after trim).
 *
 * a11y:
 *  - role=dialog + aria-modal + aria-labelledby + aria-describedby
 *  - Esc to close, click on backdrop to close
 *  - Tab / Shift+Tab cycle is trapped inside the dialog
 *  - Body scroll is locked while open
 *  - Focus moves to textarea on open and returns to the trigger on close
 */

const FOCUSABLE_SELECTOR =
  'a[href], button:not([disabled]), textarea:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])';

export interface OverrideModalProps {
  open: boolean;
  decision: AgentDecision | null;
  onClose: () => void;
  onSubmit: (decision: AgentDecision, reason: string) => void;
}

export function OverrideModal({
  open,
  decision,
  onClose,
  onSubmit,
}: OverrideModalProps) {
  const [reason, setReason] = useState("");
  const dialogRef = useRef<HTMLFormElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  // Trigger element captured when modal opens so we can restore focus on close.
  // Kept in a ref (not effect closure) so focus isn't disturbed when the parent
  // passes a fresh onClose callback every render.
  const triggerElRef = useRef<HTMLElement | null>(null);
  // Latest onClose, used inside the keydown listener without re-binding it.
  const onCloseRef = useRef(onClose);
  const titleId = useId();
  const descId = useId();

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    if (!open) {
      setReason("");
    }
  }, [open]);

  // Body scroll lock while modal is open.
  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prev;
    };
  }, [open]);

  // Capture trigger + autofocus textarea on open; restore focus on close.
  useEffect(() => {
    if (!open) {
      triggerElRef.current?.focus?.();
      return;
    }
    triggerElRef.current = document.activeElement as HTMLElement | null;
    const focusTimer = window.setTimeout(
      () => textareaRef.current?.focus(),
      0,
    );
    return () => window.clearTimeout(focusTimer);
  }, [open]);

  // Focus trap + Esc. Bound only on open transition; reads latest onClose via ref.
  useEffect(() => {
    if (!open) return;

    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") {
        e.preventDefault();
        onCloseRef.current();
        return;
      }
      if (e.key !== "Tab" || !dialogRef.current) return;

      const focusables = Array.from(
        dialogRef.current.querySelectorAll<HTMLElement>(FOCUSABLE_SELECTOR),
      );
      if (focusables.length === 0) {
        e.preventDefault();
        return;
      }

      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      const active = document.activeElement as HTMLElement | null;

      if (e.shiftKey && active === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && active === last) {
        e.preventDefault();
        first.focus();
      } else if (active && !dialogRef.current.contains(active)) {
        e.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  if (!open || !decision) return null;

  const trimmed = reason.trim();
  const canSubmit = trimmed.length > 0;

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSubmit || !decision) return;
    onSubmit(decision, trimmed);
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink/40"
      onClick={onClose}
      role="presentation"
    >
      <form
        ref={dialogRef}
        onSubmit={handleSubmit}
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        aria-describedby={descId}
        className="bg-card border border-line rounded-md p-6 w-full max-w-lg flex flex-col gap-5 shadow-[0_8px_32px_rgba(0,0,0,0.12)]"
      >
        <header className="flex flex-col gap-2">
          <span className="text-[11px] font-mono uppercase tracking-wider text-accent">
            Operator override
          </span>
          <h2
            id={titleId}
            className="font-display text-2xl text-ink leading-tight"
          >
            Override agent decision
          </h2>
        </header>

        <p id={descId} className="text-[14px] text-muted leading-relaxed">
          Agent recommended{" "}
          <span className="font-mono text-ink">{decision.action}</span> for{" "}
          <span className="font-mono text-ink">{decision.event_id}</span>. Tell
          us why you&rsquo;re choosing differently — the rationale is logged for
          audit and feeds the weekly retro.
        </p>

        <label className="flex flex-col gap-2">
          <span className="text-[11px] font-mono uppercase tracking-wider text-muted">
            Override reason
          </span>
          <textarea
            ref={textareaRef}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            rows={4}
            required
            placeholder="e.g. floor sample showed deeper crack than image captured; routing to discard."
            className="bg-bg-subtle border border-line rounded-sm p-3 text-[14px] text-ink placeholder:text-muted focus-visible:outline-none focus-visible:border-line-strong focus-visible:ring-2 focus-visible:ring-accent/30 resize-none"
          />
        </label>

        <footer className="flex items-center justify-end gap-2 pt-2">
          <button
            type="button"
            onClick={onClose}
            className="px-3 py-1.5 text-sm border border-line-strong text-ink hover:bg-bg-subtle rounded-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink focus-visible:ring-offset-2 focus-visible:ring-offset-card"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={!canSubmit}
            aria-disabled={!canSubmit}
            className="px-4 py-1.5 text-sm bg-accent text-card rounded-sm transition-colors hover:bg-accent/90 disabled:bg-muted-softer disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-card"
          >
            Save override
          </button>
        </footer>
      </form>
    </div>
  );
}
