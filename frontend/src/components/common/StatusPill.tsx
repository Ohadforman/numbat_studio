import { cls } from "../../utils/format";

export function StatusPill({ label, tone = "neutral" }: { label: string; tone?: "neutral" | "good" | "warn" | "bad" }) {
  const tones = {
    neutral: "bg-white/8 text-[color:var(--text)]",
    good: "bg-emerald-500/15 text-[color:var(--positive-text)]",
    warn: "bg-amber-500/15 text-[color:var(--warning-text)]",
    bad: "bg-rose-500/15 text-[color:var(--danger-text)]",
  };
  return <span className={cls("rounded-full px-3 py-1 text-xs font-medium", tones[tone])}>{label}</span>;
}
