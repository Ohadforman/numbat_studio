import type { ReactNode } from "react";

import { ArrowRight, Beaker, Boxes, FileCode2, FlaskConical, FolderKanban, Home, PlaySquare, Radar, Unplug, Workflow } from "lucide-react";

import { ThemeToggle } from "../common/ThemeToggle";
import { StatusPill } from "../common/StatusPill";
import type { EnvironmentStatus, ThemeMode } from "../../types/api";
import { cls } from "../../utils/format";

export type SectionId = "home" | "materials" | "geometry" | "simulation" | "lab" | "runs" | "results" | "projects" | "scripts";

const navItems: Array<{ id: SectionId; label: string; icon: typeof Home }> = [
  { id: "home", label: "Home", icon: Home },
  { id: "materials", label: "Materials", icon: Beaker },
  { id: "geometry", label: "Fiber Builder", icon: Boxes },
  { id: "simulation", label: "Simulation", icon: Radar },
  { id: "lab", label: "SBS Lab", icon: FlaskConical },
  { id: "runs", label: "Run Center", icon: PlaySquare },
  { id: "results", label: "Results", icon: Radar },
  { id: "projects", label: "Projects", icon: FolderKanban },
  { id: "scripts", label: "Script Export", icon: FileCode2 },
];

interface ShellProps {
  section: SectionId;
  onSectionChange: (section: SectionId) => void;
  theme: ThemeMode;
  onThemeChange: (theme: ThemeMode) => void;
  environment?: EnvironmentStatus;
  inspector: ReactNode;
  children: ReactNode;
  studyName: string;
  activeProjectName?: string;
  onOpenProjects: () => void;
  onDetachProject: () => void;
  workflowStates: Partial<Record<SectionId, "complete" | "current" | "upcoming">>;
}

export function AppShell({
  section,
  onSectionChange,
  theme,
  onThemeChange,
  environment,
  inspector,
  children,
  studyName,
  activeProjectName,
  onOpenProjects,
  onDetachProject,
  workflowStates,
}: ShellProps) {
  const showInspector = section !== "runs";
  const workflowItems = navItems.filter((item) => item.id !== "projects");

  return (
    <div className="min-h-screen bg-[color:var(--bg)] text-[color:var(--text)]">
      <div
        className={cls(
          "grid min-h-screen gap-4 p-4 max-lg:grid-cols-1",
          showInspector ? "grid-cols-[220px_minmax(0,1fr)_320px] max-xl:grid-cols-[220px_minmax(0,1fr)]" : "grid-cols-[220px_minmax(0,1fr)]",
        )}
      >
        <aside className="on-strong relative overflow-hidden rounded-[30px] border border-white/10 bg-[image:var(--panel-strong)] p-4 shadow-glow">
          <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top,_rgba(40,180,255,0.22),_transparent_55%)]" />
          <div className="relative flex h-full flex-col justify-between">
            <div>
              <div className="mb-8">
                <p className="font-display text-xl tracking-[0.18em] text-white">NumBAT</p>
                <p className="mt-2 text-xs uppercase tracking-[0.28em] text-cyan-200/70">Studio</p>
              </div>
              <nav className="space-y-2">
                {navItems.map((item) => {
                  const Icon = item.icon;
                  return (
                    <button
                      key={item.id}
                      onClick={() => onSectionChange(item.id)}
                      className={cls(
                        "flex w-full items-center gap-3 rounded-2xl px-3 py-3 text-left text-sm transition",
                        section === item.id ? "bg-white/14 text-white" : "text-white/60 hover:bg-white/8 hover:text-white",
                      )}
                    >
                      <Icon size={18} />
                      <span>{item.label}</span>
                    </button>
                  );
                })}
              </nav>
            </div>
            <ThemeToggle theme={theme} onToggle={onThemeChange} />
          </div>
        </aside>

        <main className="relative overflow-hidden rounded-[30px] border border-white/10 bg-[color:var(--surface)] shadow-glow">
          <div className="pointer-events-none absolute inset-0 opacity-70">
            <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_left,_rgba(40,180,255,0.16),_transparent_30%),radial-gradient(circle_at_bottom_right,_rgba(86,48,196,0.12),_transparent_30%)]" />
            <div className="absolute inset-0 bg-[linear-gradient(transparent_0%,rgba(255,255,255,0.03)_49%,transparent_50%)] bg-[length:100%_32px] animate-pulsegrid" />
          </div>
          <div className="relative h-full overflow-auto">
            <div className="on-strong sticky top-0 z-20 border-b border-white/10 bg-[linear-gradient(180deg,rgba(8,18,31,0.96),rgba(8,18,31,0.88))] px-6 py-5 backdrop-blur">
              <div className="grid gap-4 xl:grid-cols-[1.15fr_0.85fr]">
                <div className="space-y-3">
                  <div className="flex flex-wrap items-center gap-3">
                    <div className="rounded-full border border-cyan-300/20 bg-cyan-300/10 px-3 py-1 text-[11px] uppercase tracking-[0.24em] text-cyan-100">
                      Study Context
                    </div>
                    <StatusPill label={activeProjectName ? "Project-linked" : "Independent scratch study"} tone={activeProjectName ? "good" : "neutral"} />
                  </div>
                  <div className="flex flex-wrap items-end justify-between gap-4">
                    <div>
                      <h1 className="text-2xl font-semibold tracking-tight text-white">{studyName}</h1>
                      <p className="mt-1 text-sm text-[color:var(--muted)]">
                        {activeProjectName
                          ? `Attached to project ${activeProjectName}. You can keep shaping this study and save new runs back into that project.`
                          : "Working independently right now. You can continue as a scratch study or attach this setup to a project whenever you want."}
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <button onClick={onOpenProjects} className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm hover:bg-white/10">
                        <FolderKanban size={15} className="mr-2 inline" />
                        {activeProjectName ? "Manage project link" : "Attach to project"}
                      </button>
                      {activeProjectName ? (
                        <button onClick={onDetachProject} className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm hover:bg-white/10">
                          <Unplug size={15} className="mr-2 inline" />
                          Work independently
                        </button>
                      ) : null}
                    </div>
                  </div>
                </div>

                <div className="rounded-[24px] border border-white/10 bg-white/5 p-4">
                  <div className="mb-3 flex items-center gap-2">
                    <Workflow size={16} className="text-cyan-200" />
                    <p className="text-[11px] uppercase tracking-[0.24em] text-[color:var(--muted)]">Workflow Path</p>
                  </div>
                  <div className="grid gap-2 md:grid-cols-3 xl:grid-cols-4">
                    {workflowItems.map((item, index) => {
                      const state = workflowStates[item.id] ?? (section === item.id ? "current" : "upcoming");
                      const Icon = item.icon;
                      return (
                        <button
                          key={item.id}
                          onClick={() => onSectionChange(item.id)}
                          className={cls(
                            "group flex items-center gap-3 rounded-2xl border px-3 py-3 text-left transition",
                            state === "complete"
                              ? "border-emerald-400/20 bg-emerald-400/10"
                              : state === "current"
                                ? "border-cyan-300/25 bg-cyan-300/10"
                                : "border-white/10 bg-black/10 hover:bg-white/8",
                          )}
                        >
                          <div
                            className={cls(
                              "flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl",
                              state === "complete"
                                ? "bg-emerald-400/15 text-emerald-200"
                                : state === "current"
                                  ? "bg-cyan-300/15 text-cyan-100"
                                  : "bg-white/8 text-[color:var(--muted)]",
                            )}
                          >
                            <Icon size={16} />
                          </div>
                          <div className="min-w-0">
                            <p className="text-sm font-medium text-[color:var(--text)]">{item.label}</p>
                            <p className="mt-0.5 text-[10px] uppercase tracking-[0.18em] text-[color:var(--muted)]">
                              {state === "complete" ? "ready" : state === "current" ? "active" : `step ${index + 1}`}
                            </p>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                  <div className="mt-3 flex items-center gap-2 text-xs text-[color:var(--muted)]">
                    <ArrowRight size={14} />
                    Build materials, shape the radial stack, configure the study, run it, then inspect results and export code.
                  </div>
                </div>
              </div>
            </div>

            <div className="relative p-6">{children}</div>
          </div>
        </main>

        {showInspector ? (
          <aside className="on-strong overflow-auto rounded-[30px] border border-white/10 bg-[image:var(--panel-strong)] p-5 shadow-glow max-xl:hidden">
            <div className="space-y-5">
              <div>
                <p className="text-[11px] uppercase tracking-[0.26em] text-[color:var(--muted)]">Environment</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <StatusPill label={environment?.api === "ok" ? "API Ready" : "API Offline"} tone={environment?.api === "ok" ? "good" : "warn"} />
                  <StatusPill
                    label={environment?.numbat.installed ? "NumBAT Found" : "NumBAT Missing"}
                    tone={environment?.numbat.installed ? "good" : "warn"}
                  />
                </div>
              </div>
              {inspector}
            </div>
          </aside>
        ) : null}
      </div>
    </div>
  );
}
