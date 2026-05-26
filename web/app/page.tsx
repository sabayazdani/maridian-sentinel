import Link from "next/link";

export default function Home() {
  return (
    <main className="max-w-[920px] mx-auto px-14 py-32">
      <div className="space-y-8 max-w-[640px]">
        <div className="font-mono text-xs uppercase tracking-[0.18em] text-accent flex items-center gap-3">
          <span className="w-8 h-px bg-accent inline-block" aria-hidden />
          TMLS Agentic Hackathon · v0.1
        </div>

        <h1 className="font-display text-7xl leading-[0.92] tracking-[-0.04em]">
          FGF <em className="text-accent">Sentinel</em>
        </h1>

        <p className="font-display font-light text-2xl leading-snug text-muted max-w-[560px]">
          An agentic decision layer for in-factory defect handling. Computer
          vision sees the defect. The agent decides what happens next.
        </p>

        <div className="pt-2 flex items-center gap-6">
          <Link
            href="/demo"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-md bg-ink text-card text-sm hover:opacity-90 transition-opacity"
          >
            Try the live demo →
          </Link>
          <Link
            href="/dashboard"
            className="text-sm text-muted hover:text-ink transition-colors"
          >
            See aggregate dashboard
          </Link>
        </div>
      </div>
    </main>
  );
}
