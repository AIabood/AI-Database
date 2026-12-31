"use client";

const STEPS = [
  "welcome",
  "project",
  "import",
  "analyze",
  "understand",
  "configure",
  "plan",
  "generate",
  "validate",
  "export",
  "report",
] as const;

export type Step = (typeof STEPS)[number];

export function StepIndicator({ current }: { current: Step }) {
  const idx = STEPS.indexOf(current);
  return (
    <div className="step-indicator justify-center" role="list" aria-label="مراحل العملية">
      {STEPS.slice(1, -1).map((_, i) => (
        <div
          key={i}
          role="listitem"
          className={`step-dot ${i < idx ? "done" : i === idx - 1 ? "active" : ""}`}
        />
      ))}
    </div>
  );
}

export function Card({
  children,
  className = "",
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return <div className={`card p-8 ${className}`}>{children}</div>;
}

export function StatBadge({ label, value, ok = true }: { label: string; value: string | number; ok?: boolean }) {
  return (
    <div className="soft-panel flex items-center gap-2 px-3 py-2 text-sm">
      <span className={ok ? "tag-success" : "tag-danger"}>{ok ? "✓" : "✗"}</span>
      <span className="font-mono font-medium">{value}</span>
      <span className="text-[var(--muted)]">{label}</span>
    </div>
  );
}

export { STEPS };