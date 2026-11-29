import { useMemo, useState } from "react";

import { motion } from "framer-motion";
import {
  Activity,
  Bot,
  FileCode2,
  Orbit,
  Play,
  RadioTower,
  RefreshCcw,
  Search,
  Sparkles,
  TerminalSquare,
  Waves,
} from "lucide-react";

import { EmptyState } from "../../components/common/EmptyState";
import { Panel } from "../../components/common/Panel";
import { StatusPill } from "../../components/common/StatusPill";
import type { RunRecord } from "../../types/api";
import { cls, shortDate } from "../../utils/format";

interface Props {
  runs: RunRecord[];
  selectedRun?: RunRecord;
  script: string;
  logs: string;
  onCreateRun: () => void;
  onRefreshScript: () => void;
  onSelectRun: (id: string) => void;
  onRerun: (id: string) => void;
  onCancel: (id: string) => void;
}

type StageState = "complete" | "active" | "pending";

interface StageDescriptor {
  key: string;
  label: string;
  short: string;
  body: string;
  icon: typeof Activity;
  triggers: string[];
}

const RUN_STAGES: StageDescriptor[] = [
  {
    key: "queued",
    label: "Job Intake",
    short: "Preparing run payload",
    body: "The GUI is packaging geometry, simulation settings, and script export into a clean local run bundle.",
    icon: FileCode2,
    triggers: ["Preparing circular fiber workflow"],
  },
  {
    key: "materials",
    label: "Material Resolution",
    short: "Resolving NumBAT materials",
    body: "NumBAT is mapping each circular layer to physical material data, checking aliases, densities, and optical constants.",
    icon: Sparkles,
    triggers: ["Step: materials", "active materials"],
  },
  {
    key: "geometry",
    label: "Geometry + Mesh",
    short: "Building structure and meshing",
    body: "The concentric fiber is being translated into a simulation domain and meshed for optical and elastic solves.",
    icon: Orbit,
    triggers: ["Step: geometry", "Calling Gmsh", "final EM sim mesh", "final elastic sim mesh"],
  },
  {
    key: "em",
    label: "Electromagnetic Solve",
    short: "Finding optical modes",
    body: "NumBAT is solving for guided electromagnetic modes, propagation constants, and effective indices.",
    icon: RadioTower,
    triggers: ["Step: em solve", "Calculating EM modes", "EM FEM", "assembling linear system", "solving eigensystem"],
  },
  {
    key: "ac",
    label: "Acoustic Solve",
    short: "Finding elastic resonances",
    body: "The acoustic problem is now being solved to extract elastic modes, resonance frequencies, and mechanical response.",
    icon: Waves,
    triggers: ["Step: acoustic solve", "Calculating elastic modes", "AC FEM", "Doing AC mode energy"],
  },
  {
    key: "gain",
    label: "SBS Gain Extraction",
    short: "Computing PE, MB, and total gain",
    body: "Photoelastic and moving-boundary contributions are being integrated into SBS gain values and spectra.",
    icon: Bot,
    triggers: ["Step: gain extraction", "Photoelastic calc", "Moving boundary calc", "gain_spectra", "plotting electric fields", "Plotting electric fields"],
  },
];

function toneForRun(status?: string): "neutral" | "good" | "warn" | "bad" {
  if (status === "done") return "good";
  if (status === "failed") return "bad";
  if (status === "running" || status === "interrupted" || status === "cancelled") return "warn";
  return "neutral";
}

function parseLogLines(logs: string): string[] {
  return logs
    .split(/\r?\n/)
    .map((line) => line.trimEnd())
    .filter(Boolean);
}

function inferStages(logs: string, status?: string): Array<StageDescriptor & { state: StageState }> {
  const normalized = logs.toLowerCase();
  const activeIndex = RUN_STAGES.findIndex((stage) => stage.triggers.some((trigger) => normalized.includes(trigger.toLowerCase())));
  const furthestMatch = Math.max(
    ...RUN_STAGES.map((stage, index) => (stage.triggers.some((trigger) => normalized.includes(trigger.toLowerCase())) ? index : -1)),
    status === "done" ? RUN_STAGES.length - 1 : -1,
  );

  return RUN_STAGES.map((stage, index) => {
    let state: StageState = "pending";
    if (status === "done") {
      state = "complete";
    } else if (status === "failed") {
      state = index <= Math.max(furthestMatch, 0) ? "complete" : "pending";
      if (index === Math.max(furthestMatch, 0)) state = "active";
    } else if (index < furthestMatch) {
      state = "complete";
    } else if (index === (furthestMatch >= 0 ? furthestMatch : activeIndex >= 0 ? activeIndex : 0)) {
      state = status === "queued" ? "pending" : "active";
    }
    return { ...stage, state };
  });
}

function runPulseText(status?: string): string {
  if (status === "done") return "Run complete";
  if (status === "failed") return "Run halted";
  if (status === "interrupted") return "Interrupted (server restarted)";
  if (status === "cancelled") return "Cancelled";
  if (status === "running") return "Live execution";
  if (status === "queued") return "Queued locally";
  return "Ready";
}

function currentExplanation(stages: Array<StageDescriptor & { state: StageState }>, status?: string): StageDescriptor {
  if (status === "done") return RUN_STAGES[RUN_STAGES.length - 1];
  return stages.find((stage) => stage.state === "active") ?? RUN_STAGES[0];
}

export function RunCenter({ runs, selectedRun, script, logs, onCreateRun, onRefreshScript, onSelectRun, onRerun, onCancel }: Props) {
  const [searchTerm, setSearchTerm] = useState("");
  const [visibleCount, setVisibleCount] = useState(5);
  const logLines = parseLogLines(logs);
  const stages = inferStages(logs, selectedRun?.status);
  const explanation = currentExplanation(stages, selectedRun?.status);
  const progressValue = stages.filter((stage) => stage.state === "complete").length / RUN_STAGES.length;
  const latestSignal = logLines.length ? logLines[logLines.length - 1] : "Waiting for solver output";
  const filteredRuns = useMemo(() => {
    const normalizedSearch = searchTerm.trim().toLowerCase();
    if (!normalizedSearch) {
      return runs;
    }
    return runs.filter((run) => {
      const haystack = [
        run.project_name,
        run.id,
        run.status,
        String(run.simulation.wavelength_nm),
        String(run.geometry.layers.length),
      ]
        .join(" ")
        .toLowerCase();
      return haystack.includes(normalizedSearch);
    });
  }, [runs, searchTerm]);
  const visibleRuns = filteredRuns.slice(0, visibleCount);

  return (
    <div className="space-y-5">
      <div className="rounded-[28px] border border-white/10 bg-[linear-gradient(135deg,rgba(11,18,31,0.96),rgba(9,32,51,0.88),rgba(17,68,102,0.72))] p-5">
        <div className="grid gap-4 xl:grid-cols-[1.1fr_0.9fr]">
          <div>
            <p className="text-[11px] uppercase tracking-[0.28em] text-cyan-100/70">Operator Guide</p>
            <h2 className="mt-2 text-2xl font-semibold text-white">Run Center is the live execution surface.</h2>
            <p className="mt-3 max-w-3xl text-sm leading-6 text-cyan-50/80">
              Select or launch a run on the left, read the current solver phase in the center, then use the live console below to inspect what NumBAT is doing in real time.
            </p>
          </div>
          <div className="grid gap-3 md:grid-cols-3">
            {[
              { label: "1. Choose run", body: "Open an existing run or launch a fresh study." },
              { label: "2. Track stage", body: "See whether NumBAT is meshing, solving EM, solving AC, or extracting gain." },
              { label: "3. Read console", body: "Use the backend stream to inspect details, warnings, and plotting progress." },
            ].map((item) => (
              <div key={item.label} className="rounded-[22px] border border-white/10 bg-white/8 p-4">
                <p className="text-sm font-semibold text-white">{item.label}</p>
                <p className="mt-2 text-sm leading-6 text-cyan-50/75">{item.body}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="grid gap-5 xl:grid-cols-[0.34fr_0.66fr]">
        <Panel
          title="Run Center"
          eyebrow="Live Execution Surface"
          aside={
            <div className="flex gap-2">
              <button onClick={onRefreshScript} className="rounded-full bg-white/8 px-4 py-2 text-sm hover:bg-white/14">
                <TerminalSquare size={16} className="mr-2 inline" />
                Refresh script
              </button>
              <button onClick={onCreateRun} className="rounded-full bg-accent-500 px-4 py-2 text-sm font-medium text-slate-950 hover:bg-accent-300">
                <Play size={16} className="mr-2 inline" />
                Run NumBAT
              </button>
            </div>
          }
        >
          <div className="space-y-3">
            <div className="rounded-[22px] border border-white/10 bg-white/5 p-3">
              <div className="flex items-center gap-3 rounded-2xl border border-white/10 bg-black/10 px-3 py-2">
                <Search size={16} className="text-[color:var(--muted)]" />
                <input
                  value={searchTerm}
                  onChange={(event) => {
                    setSearchTerm(event.target.value);
                    setVisibleCount(5);
                  }}
                  placeholder="Search runs by study, id, status, wavelength..."
                  className="w-full bg-transparent text-sm outline-none placeholder:text-[color:var(--muted)]"
                />
              </div>
              <div className="mt-3 flex items-center justify-between text-xs uppercase tracking-[0.18em] text-[color:var(--muted)]">
                <span>{filteredRuns.length} matches</span>
                <span>Showing {Math.min(visibleRuns.length, filteredRuns.length)}</span>
              </div>
            </div>

            {visibleRuns.map((run) => (
              <button
                key={run.id}
                onClick={() => onSelectRun(run.id)}
                className={cls(
                  "block w-full rounded-[22px] border p-4 text-left transition",
                  selectedRun?.id === run.id ? "border-accent-300 bg-accent-500/10 shadow-glow" : "border-white/10 bg-white/5 hover:border-white/20 hover:bg-white/8",
                )}
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="font-medium">{run.project_name}</p>
                    <p className="mt-1 text-sm text-[color:var(--muted)]">{shortDate(run.created_at)}</p>
                  </div>
                  <StatusPill label={run.status} tone={toneForRun(run.status)} />
                </div>

                <div className="mt-4 grid gap-2 md:grid-cols-3">
                  <div className="rounded-2xl border border-white/10 bg-black/10 px-3 py-2">
                    <p className="text-[10px] uppercase tracking-[0.18em] text-[color:var(--muted)]">Geometry</p>
                    <p className="mt-1 text-sm">{run.geometry.layers.length} layers</p>
                  </div>
                  <div className="rounded-2xl border border-white/10 bg-black/10 px-3 py-2">
                    <p className="text-[10px] uppercase tracking-[0.18em] text-[color:var(--muted)]">EM / AC</p>
                    <p className="mt-1 text-sm">
                      {run.simulation.em_modes} / {run.simulation.acoustic_modes}
                    </p>
                  </div>
                  <div className="rounded-2xl border border-white/10 bg-black/10 px-3 py-2">
                    <p className="text-[10px] uppercase tracking-[0.18em] text-[color:var(--muted)]">Lambda</p>
                    <p className="mt-1 text-sm">{run.simulation.wavelength_nm} nm</p>
                  </div>
                </div>

                <div className="mt-4 flex gap-2">
                  <button
                    onClick={(event) => {
                      event.stopPropagation();
                      onRerun(run.id);
                    }}
                    className="rounded-full bg-white/8 px-3 py-1.5 text-xs hover:bg-white/12"
                  >
                    <RefreshCcw size={14} className="mr-1 inline" />
                    Rerun
                  </button>
                  {(run.status === "running" || run.status === "queued") && !run.lab_id ? (
                    <button
                      onClick={(event) => {
                        event.stopPropagation();
                        onCancel(run.id);
                      }}
                      className="rounded-full bg-rose-500/15 px-3 py-1.5 text-xs text-[color:var(--danger-text)] hover:bg-rose-500/25"
                    >
                      Cancel
                    </button>
                  ) : null}
                </div>
              </button>
            ))}
            {filteredRuns.length > visibleRuns.length ? (
              <button
                onClick={() => setVisibleCount((current) => current + 5)}
                className="w-full rounded-[22px] border border-dashed border-white/15 bg-white/5 px-4 py-3 text-sm text-[color:var(--muted)] transition hover:bg-white/10 hover:text-[color:var(--text)]"
              >
                Show 5 more runs
              </button>
            ) : null}
            {!runs.length ? <EmptyState title="No runs yet" body="Launch a simulation to populate the run history, execution stages, and live operator console." /> : null}
            {runs.length > 0 && filteredRuns.length === 0 ? (
              <EmptyState title="No matching runs" body="Try a project name, status, wavelength, or part of the run id." />
            ) : null}
          </div>
        </Panel>

        <Panel title="Execution Story" eyebrow="Dynamic Stage View">
          {selectedRun ? (
            <div className="space-y-5">
              <div className="relative overflow-hidden rounded-[28px] border border-white/10 bg-[linear-gradient(135deg,rgba(8,20,35,0.96),rgba(11,28,44,0.9),rgba(18,72,110,0.76))] p-5">
                <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_18%_18%,rgba(56,189,248,0.25),transparent_26%),radial-gradient(circle_at_86%_24%,rgba(168,85,247,0.18),transparent_24%)]" />
                <div className="relative">
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <p className="text-[11px] uppercase tracking-[0.28em] text-cyan-100/70">{runPulseText(selectedRun.status)}</p>
                      <h3 className="mt-2 text-2xl font-semibold text-white">{explanation.label}</h3>
                      <p className="mt-2 max-w-2xl text-sm text-cyan-50/80">{explanation.body}</p>
                    </div>
                    <motion.div
                      animate={selectedRun.status === "running" ? { scale: [1, 1.08, 1] } : { scale: 1 }}
                      transition={{ repeat: selectedRun.status === "running" ? Infinity : 0, duration: 2, ease: "easeInOut" }}
                      className={cls(
                        "flex h-14 w-14 items-center justify-center rounded-2xl border",
                        selectedRun.status === "done"
                          ? "border-emerald-400/30 bg-emerald-400/10 text-emerald-200"
                          : selectedRun.status === "failed"
                            ? "border-rose-400/30 bg-rose-400/10 text-rose-200"
                            : "border-cyan-300/30 bg-cyan-300/10 text-cyan-100",
                      )}
                    >
                      <explanation.icon size={26} />
                    </motion.div>
                  </div>

                  <div className="mt-5 h-2 overflow-hidden rounded-full bg-white/10">
                    <motion.div
                      initial={false}
                      animate={{ width: `${Math.max(progressValue * 100, selectedRun.status === "running" ? 14 : 4)}%` }}
                      transition={{ type: "spring", stiffness: 120, damping: 20 }}
                      className="h-full rounded-full bg-[linear-gradient(90deg,#38bdf8,#a78bfa,#22c55e)]"
                    />
                  </div>

                  <div className="mt-5 grid gap-3 xl:grid-cols-2">
                    {stages.map((stage, index) => {
                      const Icon = stage.icon;
                      return (
                        <motion.div
                          key={stage.key}
                          initial={{ opacity: 0, y: 10 }}
                          animate={{ opacity: 1, y: 0 }}
                          transition={{ delay: index * 0.04 }}
                          className={cls(
                            "rounded-[22px] border px-4 py-4",
                            stage.state === "complete"
                              ? "border-emerald-400/25 bg-emerald-400/8"
                              : stage.state === "active"
                                ? "border-cyan-300/30 bg-cyan-300/10"
                                : "border-white/10 bg-black/10",
                          )}
                        >
                          <div className="flex items-start gap-3">
                            <div
                              className={cls(
                                "flex h-10 w-10 items-center justify-center rounded-2xl",
                                stage.state === "complete"
                                  ? "bg-emerald-400/15 text-emerald-200"
                                  : stage.state === "active"
                                    ? "bg-cyan-300/15 text-cyan-100"
                                    : "bg-white/8 text-[color:var(--muted)]",
                              )}
                            >
                              <Icon size={18} />
                            </div>
                            <div className="min-w-0">
                              <p className="font-medium">{stage.label}</p>
                              <p className="mt-1 text-xs uppercase tracking-[0.18em] text-[color:var(--muted)]">{stage.short}</p>
                              <p className="mt-2 text-sm text-[color:var(--muted)]">{stage.body}</p>
                            </div>
                          </div>
                        </motion.div>
                      );
                    })}
                  </div>
                </div>
              </div>

              <div className="grid gap-4 md:grid-cols-3">
                <div className="rounded-[22px] border border-white/10 bg-white/5 p-4">
                  <p className="text-[11px] uppercase tracking-[0.2em] text-[color:var(--muted)]">Run State</p>
                  <p className="mt-2 text-lg font-semibold">{selectedRun.status}</p>
                </div>
                <div className="rounded-[22px] border border-white/10 bg-white/5 p-4">
                  <p className="text-[11px] uppercase tracking-[0.2em] text-[color:var(--muted)]">Latest Signal</p>
                  <p className="mt-2 text-sm text-[color:var(--text)]">{latestSignal}</p>
                </div>
                <div className="rounded-[22px] border border-white/10 bg-white/5 p-4">
                  <p className="text-[11px] uppercase tracking-[0.2em] text-[color:var(--muted)]">Telemetry</p>
                  <p className="mt-2 text-sm text-[color:var(--text)]">{logLines.length} live log events captured</p>
                </div>
              </div>

              <div className="rounded-[22px] border border-white/10 bg-white/5 p-4">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <p className="text-[11px] uppercase tracking-[0.2em] text-[color:var(--muted)]">Script Export</p>
                    <p className="mt-2 text-sm text-[color:var(--muted)]">
                      The runnable Python export is still available, but it now lives as a secondary artifact instead of occupying the main execution workspace.
                    </p>
                  </div>
                  <StatusPill label={script ? "Ready" : "Pending"} tone={script ? "good" : "neutral"} />
                </div>
              </div>
            </div>
          ) : (
            <EmptyState title="No run selected" body="Pick a run to open the live execution story, stage rail, and backend operator console." />
          )}
        </Panel>
      </div>

      <Panel title="Live Log Console" eyebrow="Backend Stream">
        {selectedRun ? (
          <div className="grid gap-4 xl:grid-cols-[0.28fr_0.72fr]">
            <div className="rounded-[22px] border border-white/10 bg-white/5 p-4">
              <p className="text-[11px] uppercase tracking-[0.22em] text-[color:var(--muted)]">What NumBAT Is Doing</p>
              <p className="mt-2 text-sm text-[color:var(--muted)]">
                Short live explanations translated from the solver stream so you can track intent, not just raw terminal text.
              </p>
              <div className="mt-4 space-y-3">
                {logLines.slice(-8).reverse().map((line, index) => (
                  <motion.div
                    key={`${line}-${index}`}
                    initial={{ opacity: 0, x: -10 }}
                    animate={{ opacity: 1, x: 0 }}
                    className="rounded-2xl border border-white/10 bg-black/10 px-3 py-3 text-sm"
                  >
                    {line}
                  </motion.div>
                ))}
              </div>
            </div>

            <div className="relative overflow-hidden rounded-[22px] border border-white/10 bg-slate-950/85">
              <div className="flex items-center justify-between border-b border-white/10 px-4 py-3">
                <div className="flex items-center gap-2">
                  <span className="h-2.5 w-2.5 rounded-full bg-rose-400/80" />
                  <span className="h-2.5 w-2.5 rounded-full bg-amber-300/80" />
                  <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
                  <span className="ml-3 text-xs uppercase tracking-[0.22em] text-cyan-100/60">Solver Console</span>
                </div>
                <StatusPill label={runPulseText(selectedRun.status)} tone={toneForRun(selectedRun.status)} />
              </div>
              <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top_right,rgba(56,189,248,0.08),transparent_24%)]" />
              <pre className="relative max-h-[520px] overflow-auto p-4 font-mono text-sm leading-6 text-cyan-100">
                {logs || "Select a run to stream logs."}
              </pre>
            </div>
          </div>
        ) : (
          <EmptyState title="Live console waiting" body="As soon as you select a run, the backend log stream and short operator explanations will animate here." />
        )}
      </Panel>
    </div>
  );
}
