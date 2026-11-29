import { CheckCircle2, AlertTriangle, HelpCircle } from "lucide-react";

import { Panel } from "../../components/common/Panel";
import type { LabRecord } from "../../types/api";

const pct = (value: number | null) => (value === null || value === undefined ? "—" : `${(value * 100).toFixed(2)}%`);

/** Verdict of a mesh convergence campaign: relative change of frequency and gain between mesh levels. */
export function ConvergencePanel({ lab }: { lab: LabRecord }) {
  const verdict = lab.summary.convergence;
  if (!verdict) return null;
  const tone =
    verdict.status === "converged"
      ? { icon: CheckCircle2, cls: "border-emerald-400/40 bg-emerald-500/10 text-emerald-200", title: "Mesh converged" }
      : verdict.status === "not_converged"
        ? { icon: AlertTriangle, cls: "border-amber-400/50 bg-amber-500/10 text-amber-200", title: "Mesh not converged" }
        : { icon: HelpCircle, cls: "border-white/15 bg-white/5 text-[color:var(--text)]", title: "Convergence could not be assessed" };
  const Icon = tone.icon;
  return (
    <Panel title={tone.title} eyebrow="Mesh convergence check" aside={<Icon size={18} />}>
      <div className={`rounded-2xl border px-4 py-3 text-sm ${tone.cls}`}>{verdict.message}</div>
      {verdict.steps.length ? (
        <table className="mt-4 w-full text-sm">
          <thead className="text-left text-[color:var(--muted)]">
            <tr>
              <th className="px-3 py-2">Mesh step (radial resolution)</th>
              <th className="px-3 py-2">Δ Brillouin frequency</th>
              <th className="px-3 py-2">Δ peak gain</th>
            </tr>
          </thead>
          <tbody>
            {verdict.steps.map((step) => (
              <tr key={`${step.from_resolution}-${step.to_resolution}`} className="border-t border-white/10">
                <td className="px-3 py-2">{step.from_resolution} → {step.to_resolution}</td>
                <td className="px-3 py-2 font-mono">{pct(step.frequency_change)}</td>
                <td className="px-3 py-2 font-mono">{pct(step.gain_change)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
      <p className="mt-3 text-xs text-[color:var(--muted)]">
        Tolerances: frequency {pct(verdict.tolerances.frequency)}, gain {pct(verdict.tolerances.gain)} between the two finest meshes.
        {verdict.recommended_resolution ? ` Radial resolution ${verdict.recommended_resolution} is sufficient for this design.` : ""}
      </p>
    </Panel>
  );
}
