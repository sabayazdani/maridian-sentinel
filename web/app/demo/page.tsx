"use client";

import { useState } from "react";

export default function DemoPage() {
  const [output, setOutput] = useState<string>("");
  const [running, setRunning] = useState(false);

  const runEcho = async () => {
    setOutput("");
    setRunning(true);
    try {
      const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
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
    <main className="min-h-screen p-8">
      <div className="max-w-2xl mx-auto space-y-6">
        <header>
          <h1 className="font-display text-3xl">Hello-world stream</h1>
          <p className="text-sm text-muted">
            E1-T5 end-to-end check. Posts to <code className="font-mono">/agent/echo</code> and renders the SSE response.
          </p>
        </header>

        <button
          onClick={runEcho}
          disabled={running}
          className="px-4 py-2 rounded-md bg-ink text-card disabled:opacity-50"
        >
          {running ? "Streaming…" : "Run echo"}
        </button>

        <pre className="font-mono text-sm bg-card rounded-md p-4 min-h-[120px] whitespace-pre-wrap">
          {output || "(idle)"}
        </pre>
      </div>
    </main>
  );
}
