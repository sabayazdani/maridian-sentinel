"use client";

import { useState } from "react";
import type { DefectEvent } from "@shared/contracts";
import { ReasoningStream } from "@/components/ReasoningStream";
import { SimulatorPanel } from "@/components/SimulatorPanel";

export default function DemoPage() {
  const [output, setOutput] = useState<string>("");
  const [running, setRunning] = useState(false);
  const [activeDefect, setActiveDefect] = useState<DefectEvent | null>(null);
  const [streamKey, setStreamKey] = useState(0);

  const handleDefectSimulated = (defect: DefectEvent) => {
    setActiveDefect(defect);
    setStreamKey((k) => k + 1);
  };

  const runEcho = async () => {
    setOutput("");
    setRunning(true);
    try {
      const apiUrl =
        process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
      const res = await fetch(`${apiUrl}/agent/echo`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: "hello sentinel" }),
      });
      if (!res.body) {
        setOutput("(no stream body)");
        return;
      }
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        const chunk = decoder.decode(value, { stream: true });
        for (const line of chunk.split("\n")) {
          const trimmed = line.trim();
          if (!trimmed.startsWith("data:")) continue;
          const payload = trimmed.slice(5).trim();
          if (!payload) continue;
          setOutput((prev) => prev + (prev ? " " : "") + payload);
        }
      }
    } catch (e) {
      setOutput(`error: ${String(e)}`);
    } finally {
      setRunning(false);
    }
  };

  return (
    <main className="mx-auto max-w-3xl px-6 py-12 flex flex-col gap-10">
      <header className="flex flex-col gap-3">
        <span className="text-[11px] font-mono uppercase tracking-wider text-accent">
          Demo · End-to-end flow
        </span>
        <h1 className="font-display text-4xl text-ink leading-tight">
          Decision loop
        </h1>
        <p className="text-[15px] text-muted leading-relaxed">
          Simulate a defect, watch the agent reason in real time, then review
          the recovery decision. Decision card wires in via E5-T4 follow-up.
        </p>
      </header>

      <SimulatorPanel onDefectSimulated={handleDefectSimulated} />

      <ReasoningStream defect={activeDefect} runKey={streamKey} />

      <section
        className="bg-card border border-line rounded-md p-6 flex flex-col gap-4"
        aria-labelledby="diagnostic-heading"
      >
        <header className="flex flex-col gap-1">
          <span className="text-[11px] font-mono uppercase tracking-wider text-muted">
            E1-T5 · Diagnostic
          </span>
          <h2
            id="diagnostic-heading"
            className="font-display text-xl text-ink leading-tight"
          >
            Hello-world echo stream
          </h2>
          <p className="text-[13px] text-muted leading-relaxed">
            Verifies the SSE pipe between FE and API. Kept for ops debugging
            — will be removed once the full decision flow lands.
          </p>
        </header>

        <button
          onClick={runEcho}
          disabled={running}
          className="self-start px-4 py-2 text-sm border border-line-strong text-ink hover:bg-bg-subtle disabled:opacity-50 rounded-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ink focus-visible:ring-offset-2 focus-visible:ring-offset-card"
        >
          {running ? "Streaming…" : "Run echo"}
        </button>

        <pre className="font-mono text-sm bg-bg-subtle border border-line rounded-sm p-3 min-h-[80px] whitespace-pre-wrap text-ink">
          {output || "(idle)"}
        </pre>
      </section>
    </main>
  );
}
