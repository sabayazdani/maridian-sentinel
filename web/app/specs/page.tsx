export default function SpecsPage() {
  return (
    <main className="max-w-[920px] mx-auto px-14 py-24">
      <div className="space-y-5 max-w-[600px]">
        <div className="font-mono text-xs uppercase tracking-[0.14em] text-muted-soft flex items-center gap-2.5">
          <span className="text-accent font-medium">QA ·</span> Customer specs
        </div>
        <h1 className="font-display text-5xl tracking-[-0.02em]">Specs</h1>
        <p className="text-muted">
          Read-only viewer for per-customer SKU specs — cosmetic tolerance,
          structural tolerance, repack rules, SLA fill rate, alternate pack
          formats. The QA Manager owns these in their system; Sentinel reads
          but never writes.
        </p>
      </div>
    </main>
  );
}
