import { Activity, Cpu, FlaskConical, Grid3x3, Play, Square, Trophy } from "lucide-react";

import { EmptyState } from "../../components/common/EmptyState";
import { Panel } from "../../components/common/Panel";
import type { LabRecord, SweepDefinition } from "../../types/api";
import { ConvergencePanel } from "./ConvergencePanel";
import { SweepResults } from "./SweepResults";

interface Props {
  labs: LabRecord[];
  sweeps: SweepDefinition[];
  workerCount: number;
  baseResolution: number;
  onWorkerCount: (value: number) => void;
  onRun: () => void;
  onCancel: (labId: string) => void;
  onConvergence: () => void;
}

const ACTIVE = new Set(["queued", "running", "cancelling"]);

const labelFor = (parameter: string) => parameter.replace(/_/g, " ");

export function SbsLab({ labs, sweeps, workerCount, baseResolution, onWorkerCount, onRun, onCancel, onConvergence }: Props) {
  const enabledSweeps = sweeps.filter((sweep) => sweep.values.length > 0);
  const combinations = enabledSweeps.reduce((count, sweep) => count * sweep.values.length, 1);
  const latest = labs[0];
  const finishedRuns = latest ? latest.completed_runs + latest.failed_runs + (latest.cancelled_runs ?? 0) : 0;
  const progress = latest ? Math.round((finishedRuns / Math.max(latest.total_runs, 1)) * 100) : 0;
  const latestActive = latest ? ACTIVE.has(latest.status) : false;
  const convergenceLevels = [1, 1.5, 2].map((factor) => Math.round(baseResolution * factor));
  const best = latest?.summary.best_run;
  const campaignScale = combinations > 1000 ? "large" : combinations > 100 ? "moderate" : "small";

  return (
    <div className="space-y-5">
      <Panel title="SBS Lab" eyebrow="Parallel Sweep Orchestrator" aside={<FlaskConical className="text-[color:var(--accent-text)]" size={20} />}>
        <div className="grid gap-5 xl:grid-cols-[1fr_0.8fr]">
          <div>
            <h2 className="text-xl font-semibold">Execute a controlled SBS parameter study.</h2>
            <p className="mt-2 max-w-2xl text-sm text-[color:var(--muted)]">
              Each point runs in its own NumBAT process, keeping solver state and outputs isolated. Each worker uses one BLAS thread, so worker count—not nested threading—sets CPU parallelism.
            </p>
            <div className="mt-5 grid gap-3 sm:grid-cols-3">
              <div className="rounded-2xl border border-white/10 bg-white/5 p-4"><p className="text-2xl font-semibold text-[color:var(--accent-text)]">{combinations}</p><p className="mt-1 text-xs uppercase tracking-[0.18em] text-[color:var(--muted)]">Run points</p></div>
              <div className="rounded-2xl border border-white/10 bg-white/5 p-4"><p className="text-2xl font-semibold text-[color:var(--accent-text)]">{enabledSweeps.length}</p><p className="mt-1 text-xs uppercase tracking-[0.18em] text-[color:var(--muted)]">Axes</p></div>
              <div className="rounded-2xl border border-white/10 bg-white/5 p-4"><p className="text-2xl font-semibold text-[color:var(--accent-text)]">{workerCount}</p><p className="mt-1 text-xs uppercase tracking-[0.18em] text-[color:var(--muted)]">Workers</p></div>
            </div>
          </div>
          <div className="rounded-[24px] border border-cyan-300/20 bg-cyan-300/8 p-5">
            <label className="block text-sm font-medium"><Cpu className="mr-2 inline text-[color:var(--accent-text)]" size={16} />Parallel worker processes</label>
            <input className="mt-4 w-full accent-cyan-300" type="range" min="1" max="64" value={workerCount} onChange={(event) => onWorkerCount(Number(event.target.value))} />
            <div className="mt-2 flex justify-between text-xs text-[color:var(--muted)]"><span>Gentle: 1</span><span>Selected: {workerCount}</span><span>Max: 64</span></div>
            <p className="mt-3 text-xs leading-5 text-[color:var(--muted)]">Use roughly the available physical cores for a dedicated study; leave one or more free when working interactively. More workers increase RAM demand because every point owns its mesh and modes.</p>
            <button onClick={onRun} disabled={combinations < 1} className="mt-5 w-full rounded-full bg-cyan-300 px-4 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-200 disabled:opacity-50"><Play className="mr-2 inline" size={16} />Run {combinations.toLocaleString()} point{combinations === 1 ? "" : "s"}</button>
            <button onClick={onConvergence} className="mt-3 w-full rounded-full border border-cyan-300/40 px-4 py-2.5 text-sm font-medium hover:bg-cyan-300/10"><Grid3x3 className="mr-2 inline" size={16} />Check mesh convergence ({convergenceLevels.join(" → ")})</button>
            <p className="mt-2 text-xs leading-5 text-[color:var(--muted)]">Re-solves the current design at three mesh resolutions and reports whether the Brillouin frequency and peak gain have stopped changing.</p>
          </div>
        </div>
        <div className="mt-5 rounded-2xl border border-white/10 bg-black/10 p-4 text-sm leading-6 text-[color:var(--muted)]">
          <span className="font-medium text-[color:var(--text)]">Campaign size: {campaignScale}.</span>{" "}
          {enabledSweeps.length === 0
            ? "Add at least one meaningful axis before launching a Lab study."
            : `This design is ${enabledSweeps.map((sweep) => `${sweep.values.length} ${labelFor(sweep.parameter)} value${sweep.values.length === 1 ? "" : "s"}`).join(" × ")}, giving ${combinations.toLocaleString()} independent solve${combinations === 1 ? "" : "s"}. Run a small convergence sweep first; use broad Cartesian campaigns only after narrowing the geometry and mode set.`}
        </div>
        <div className="mt-5 flex flex-wrap gap-2">
          {enabledSweeps.map((sweep) => <span key={sweep.parameter} className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-sm"><span className="capitalize text-[color:var(--accent-text)]">{labelFor(sweep.parameter)}</span><span className="ml-2 text-[color:var(--muted)]">{sweep.values.join(", ")}</span></span>)}
        </div>
      </Panel>

      {latest ? <>
        <Panel
          title={latest.name}
          eyebrow={`Latest ${latest.kind === "convergence" ? "convergence check" : "campaign"} · ${latest.status.replace(/_/g, " ")}`}
          aside={
            latestActive ? (
              <button onClick={() => onCancel(latest.id)} disabled={latest.status === "cancelling"} className="rounded-full bg-rose-500/15 px-3 py-1.5 text-xs font-medium text-[color:var(--danger-text)] hover:bg-rose-500/25 disabled:opacity-60">
                <Square className="mr-1 inline" size={12} />{latest.status === "cancelling" ? "Cancelling…" : "Cancel campaign"}
              </button>
            ) : (
              <Activity className="text-[color:var(--accent-text)]" size={18} />
            )
          }
        >
          <div className="h-2 overflow-hidden rounded-full bg-white/10"><div className="h-full bg-cyan-300 transition-all" style={{ width: `${progress}%` }} /></div>
          <div className="mt-3 flex flex-wrap gap-x-6 gap-y-2 text-sm text-[color:var(--muted)]"><span>{progress}% complete</span><span>{latest.completed_runs} succeeded</span><span>{latest.failed_runs} failed</span>{latest.cancelled_runs ? <span>{latest.cancelled_runs} cancelled</span> : null}<span>{latest.total_runs} total</span></div>
        </Panel>
        {latest.kind === "convergence" ? <ConvergencePanel lab={latest} /> : null}
        <SweepResults key={latest.id} lab={latest} />
        {best ? <Panel title="Sweep conclusion" eyebrow="Ranked by peak SBS gain" aside={<Trophy className="text-amber-200" size={18} />}>
          <div className="grid gap-3 md:grid-cols-3">
            {Object.entries(best).filter(([key]) => key !== "run_id").slice(0, 9).map(([key, value]) => <div key={key} className="rounded-2xl border border-white/10 bg-white/5 p-3"><p className="text-xs capitalize text-[color:var(--muted)]">{labelFor(key)}</p><p className="mt-1 truncate font-medium">{String(value)}</p></div>)}
          </div>
          <p className="mt-4 text-sm leading-6 text-[color:var(--muted)]">Best run: <span className="font-mono text-[color:var(--accent-text)]">{String(best.run_id)}</span>. Treat the ranking as a candidate list: re-run the leading points with a finer mesh, sufficient boundary padding, and enough modes to confirm that the gain ordering is physical. The full ranked table and raw results are retained with the campaign.</p>
        </Panel> : null}
      </> : <EmptyState title="No Lab campaign yet" body="Define one or more sweep axes in Simulation, then launch the design here." />}
    </div>
  );
}
