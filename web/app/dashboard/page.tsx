export default function DashboardPage() {
  return (
    <main className="max-w-[920px] mx-auto px-14 py-24">
      <div className="space-y-5 max-w-[600px]">
        <div className="font-mono text-xs uppercase tracking-[0.14em] text-muted-soft flex items-center gap-2.5">
          <span className="text-accent font-medium">E5 ·</span> Aggregate
          analytics
        </div>
        <h1 className="font-display text-5xl tracking-[-0.02em]">Dashboard</h1>
        <p className="text-muted">
          Aggregate decision metrics across runs — total decisions, action mix,
          $ recovery vs blanket discard, override rate, patterns detected,
          batches recovered. Stub for now. Lands with{" "}
          <span className="font-mono text-ink">E5-T8</span> on Thu.
        </p>
      </div>
    </main>
  );
}
