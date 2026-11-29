import { motion } from "framer-motion";
import { Activity, ArrowRight, FilePlus2, FolderClock, Microscope, Orbit, PlaySquare, Workflow } from "lucide-react";

import { Panel } from "../components/common/Panel";
import { StatusPill } from "../components/common/StatusPill";
import type { EnvironmentStatus, ProjectSummary, RunRecord } from "../types/api";
import type { SectionId } from "../components/layout/AppShell";
import { shortDate } from "../utils/format";

export function HomePage({
  environment,
  projects,
  runs,
  onGoToSection,
  hasActiveProject,
}: {
  environment?: EnvironmentStatus;
  projects: ProjectSummary[];
  runs: RunRecord[];
  onGoToSection: (section: SectionId) => void;
  hasActiveProject: boolean;
}) {
  return (
    <div className="space-y-5">
      <motion.section
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        className="relative overflow-hidden rounded-[32px] border border-white/10 bg-[linear-gradient(135deg,rgba(8,20,35,0.94),rgba(17,24,39,0.74),rgba(18,86,124,0.68))] p-8 shadow-glow"
      >
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_20%_20%,rgba(40,180,255,0.28),transparent_28%),radial-gradient(circle_at_85%_10%,rgba(139,92,246,0.18),transparent_20%)]" />
        <div className="relative grid gap-6 lg:grid-cols-[1.1fr_0.9fr]">
          <div>
            <p className="text-[11px] uppercase tracking-[0.34em] text-cyan-100/70">Premium Circular Fiber Workspace</p>
            <h1 className="mt-4 max-w-3xl font-display text-5xl leading-tight text-white">
              Engineer layered round fibers with a serious interface for NumBAT.
            </h1>
            <p className="mt-5 max-w-2xl text-base text-cyan-50/80">
              Browse materials, sculpt concentric geometries, configure studies, launch runs, inspect results, and export clean Python scripts from one local workstation.
            </p>
            <div className="mt-6 flex flex-wrap gap-3">
              <StatusPill label={environment?.numbat.installed ? "NumBAT detected" : "NumBAT adapter fallback"} tone={environment?.numbat.installed ? "good" : "warn"} />
              <StatusPill label="Circular fibers only" tone="neutral" />
              <StatusPill label="FastAPI + React + Vite" tone="neutral" />
            </div>
            <div className="mt-7 flex flex-wrap gap-3">
              <button
                onClick={() => onGoToSection("materials")}
                className="rounded-full bg-cyan-300 px-5 py-3 text-sm font-medium text-slate-950 transition hover:bg-cyan-200"
              >
                Start a new study
              </button>
              <button
                onClick={() => onGoToSection("projects")}
                className="rounded-full border border-white/10 bg-white/8 px-5 py-3 text-sm text-white transition hover:bg-white/12"
              >
                {hasActiveProject ? "Manage current project" : "Attach or open a project"}
              </button>
            </div>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            {[
              { icon: Microscope, label: "Materials ready", value: "Flexible metadata browser" },
              { icon: Workflow, label: "Geometry stack", value: "Concentric layer builder" },
              { icon: Activity, label: "Run orchestration", value: "Live script + logs" },
              { icon: FolderClock, label: "Project persistence", value: "Local JSON bundles" },
            ].map((item) => (
              <div key={item.label} className="rounded-[24px] border border-white/10 bg-white/8 p-5 backdrop-blur">
                <item.icon className="text-cyan-200" />
                <p className="mt-4 text-sm uppercase tracking-[0.2em] text-cyan-100/60">{item.label}</p>
                <p className="mt-2 text-lg text-white">{item.value}</p>
              </div>
            ))}
          </div>
        </div>
      </motion.section>

      <div className="grid gap-5 xl:grid-cols-[1.1fr_0.9fr]">
        <Panel title="How to work here" eyebrow="Clear Study Flow">
          <div className="space-y-4">
            {[
              {
                icon: FilePlus2,
                title: "Start independently or attach to a project",
                body: "Every study can begin as a scratch workspace. If you want continuity, open Projects and link the current setup to a saved project at any time.",
                cta: "Projects",
                target: "projects" as SectionId,
              },
              {
                icon: Microscope,
                title: "Curate materials, then shape the radial stack",
                body: "Pick or compare materials first, then move into the fiber builder to generate a multilayer concentric profile or formula-driven shell stack.",
                cta: "Materials",
                target: "materials" as SectionId,
              },
              {
                icon: Orbit,
                title: "Configure the study and launch a run",
                body: "Set wavelength, mode counts, outputs, and sweeps in Simulation. Then Run Center becomes the operator surface for the live execution story and console.",
                cta: "Simulation",
                target: "simulation" as SectionId,
              },
              {
                icon: PlaySquare,
                title: "Inspect results and export code",
                body: "After a run completes, use Results for spectra and figure galleries, then Script Export for a clean Python reproduction of the current setup.",
                cta: "Results",
                target: "results" as SectionId,
              },
            ].map((step, index) => (
              <button
                key={step.title}
                onClick={() => onGoToSection(step.target)}
                className="flex w-full items-start gap-4 rounded-[24px] border border-white/10 bg-white/5 p-4 text-left transition hover:bg-white/10"
              >
                <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-cyan-300/12 text-cyan-100">
                  <step.icon size={20} />
                </div>
                <div className="min-w-0">
                  <p className="text-[11px] uppercase tracking-[0.24em] text-[color:var(--muted)]">Step {index + 1}</p>
                  <p className="mt-2 text-base font-semibold text-[color:var(--text)]">{step.title}</p>
                  <p className="mt-2 text-sm leading-6 text-[color:var(--muted)]">{step.body}</p>
                </div>
                <div className="mt-1 flex shrink-0 items-center gap-2 text-sm text-cyan-100">
                  {step.cta}
                  <ArrowRight size={15} />
                </div>
              </button>
            ))}
          </div>
        </Panel>

        <Panel title="Quick start lanes" eyebrow="Entry Points">
          <div className="space-y-3">
            {[
              {
                title: "Scratch study",
                body: "Jump straight into materials and geometry without committing to a saved project yet.",
                target: "materials" as SectionId,
              },
              {
                title: "Project-backed study",
                body: "Open or duplicate a project first, then continue with a named study context and persistent run history.",
                target: "projects" as SectionId,
              },
              {
                title: "Return to execution",
                body: "Go back to Run Center when you already have a configured study and want live progress, logs, and reruns.",
                target: "runs" as SectionId,
              },
            ].map((lane) => (
              <button
                key={lane.title}
                onClick={() => onGoToSection(lane.target)}
                className="w-full rounded-[24px] border border-white/10 bg-[linear-gradient(135deg,rgba(255,255,255,0.06),rgba(255,255,255,0.03))] p-4 text-left hover:bg-white/10"
              >
                <p className="text-base font-semibold">{lane.title}</p>
                <p className="mt-2 text-sm leading-6 text-[color:var(--muted)]">{lane.body}</p>
              </button>
            ))}
          </div>
        </Panel>
      </div>

      <div className="grid gap-5 xl:grid-cols-[1fr_1fr_1fr]">
        <Panel title="Environment status" eyebrow="Local checks">
          <div className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span>API</span>
              <StatusPill label={environment?.api === "ok" ? "Online" : "Offline"} tone={environment?.api === "ok" ? "good" : "bad"} />
            </div>
            <div className="flex items-center justify-between">
              <span>NumBAT</span>
              <StatusPill label={environment?.numbat.installed ? "Installed" : "Missing"} tone={environment?.numbat.installed ? "good" : "warn"} />
            </div>
            <p className="text-[color:var(--muted)]">{environment?.numbat.detail ?? "Waiting for backend..."}</p>
          </div>
        </Panel>
        <Panel title="Recent projects" eyebrow="Workspace">
          <div className="space-y-3">
            {projects.slice(0, 3).map((project) => (
              <div key={project.id} className="rounded-2xl border border-white/10 bg-white/5 p-3">
                <p className="font-medium">{project.name}</p>
                <p className="mt-1 text-sm text-[color:var(--muted)]">{shortDate(project.updated_at)}</p>
              </div>
            ))}
          </div>
        </Panel>
        <Panel title="Recent runs" eyebrow="Execution history">
          <div className="space-y-3">
            {runs.slice(0, 3).map((run) => (
              <div key={run.id} className="rounded-2xl border border-white/10 bg-white/5 p-3">
                <div className="flex items-center justify-between">
                  <p className="font-medium">{run.project_name}</p>
                  <StatusPill label={run.status} tone={run.status === "done" ? "good" : "warn"} />
                </div>
                <p className="mt-1 text-sm text-[color:var(--muted)]">{shortDate(run.created_at)}</p>
              </div>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
}
