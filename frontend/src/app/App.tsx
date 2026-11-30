import { startTransition, useEffect, useMemo, useState } from "react";

import { CodeViewer } from "../components/common/CodeViewer";
import { EmptyState } from "../components/common/EmptyState";
import { Panel } from "../components/common/Panel";
import { AppShell, type SectionId } from "../components/layout/AppShell";
import { CircularFiberStudio } from "../features/geometry/CircularFiberStudio";
import { ProfileImport } from "../features/geometry/ProfileImport";
import { MaterialLibrary } from "../features/materials/MaterialLibrary";
import { ProjectManager } from "../features/projects/ProjectManager";
import { ResultsViewer } from "../features/results/ResultsViewer";
import { RunCenter } from "../features/runs/RunCenter";
import { SbsLab } from "../features/lab/SbsLab";
import { SimulationSetup } from "../features/simulation/SimulationSetup";
import { useLocalTheme } from "../hooks/useLocalTheme";
import { HomePage } from "../pages/HomePage";
import { api } from "../services/api";
import type {
  EnvironmentStatus,
  FiberGeometry,
  GeometryPreset,
  GeometryValidationResponse,
  MaterialRecord,
  ProjectRecord,
  ProjectSummary,
  ResultPayload,
  RunRecord,
  LabRecord,
  SimulationConfig,
} from "../types/api";
import { shortDate } from "../utils/format";

const initialGeometry: FiberGeometry = {
  name: "Standard Fiber",
  type: "concentric_circular_fiber",
  layers: [
    { id: "core", name: "Core", material_id: "germania_doped_silica", radius_um: 4.1, color: "#28b4ff", visible: true },
    { id: "cladding", name: "Cladding", material_id: "silica_fused", radius_um: 62.5, color: "#6058ff", visible: true },
  ],
  show_jacket_overlay: false,
};

const initialSimulation: SimulationConfig = {
  project_name: "Standard Fiber Study",
  wavelength_nm: 1550,
  em_modes: 8,
  acoustic_modes: 6,
  pump_mode: 0,
  stokes_mode: 0,
  domain_radius_um: 62.5,
  mesh: { radial_resolution: 120, boundary_padding_um: 8, polynomial_order: 2 },
  solver_backend: "petsc",
  output_folder_name: "latest",
  notes: "",
  advanced: {
    cache_modes: true,
    radiation_loss_estimate: true,
    outputs: {
      em_mode_heatmaps_e: true,
      em_mode_heatmaps_h: false,
      ac_mode_heatmaps: true,
      ac_mode_cuts_1d: false,
      gain_spectrum_linear: true,
      gain_spectrum_log: true,
      gain_spectrum_db: true,
      gain_spectrum_zoom: true,
      export_spectrum_csv: true,
      write_em_field_data: false,
      write_ac_field_data: false,
    },
  },
  sweeps: [{ parameter: "wavelength", values: [1450, 1550, 1650], label: "Wavelength sweep" }],
};

export default function App() {
  const { theme, setTheme } = useLocalTheme();
  const [section, setSection] = useState<SectionId>("home");
  const [materials, setMaterials] = useState<MaterialRecord[]>([]);
  const [geometry, setGeometry] = useState<FiberGeometry>(initialGeometry);
  const [simulation, setSimulation] = useState<SimulationConfig>(initialSimulation);
  const [validation, setValidation] = useState<GeometryValidationResponse>();
  const [presets, setPresets] = useState<GeometryPreset[]>([]);
  const [environment, setEnvironment] = useState<EnvironmentStatus>();
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [runs, setRuns] = useState<RunRecord[]>([]);
  const [labs, setLabs] = useState<LabRecord[]>([]);
  const [labWorkers, setLabWorkers] = useState(() => Math.max(1, Math.min(64, (navigator.hardwareConcurrency || 4) - 1)));
  const [selectedRunId, setSelectedRunId] = useState<string>();
  const [logs, setLogs] = useState("");
  const [script, setScript] = useState("");
  const [result, setResult] = useState<ResultPayload>();
  const [selectedMaterialId, setSelectedMaterialId] = useState<string>();
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [activeProjectId, setActiveProjectId] = useState<string>();

  const selectedRun = runs.find((run) => run.id === selectedRunId);
  const activeProject = projects.find((project) => project.id === activeProjectId);
  const workflowStates: Partial<Record<SectionId, "complete" | "current" | "upcoming">> = useMemo(() => {
    const materialsReady = materials.length > 0;
    const geometryReady = geometry.layers.length > 0;
    const simulationReady = Boolean(simulation.project_name && simulation.wavelength_nm > 0);
    const runReady = runs.length > 0;
    const resultReady = Boolean(result?.summary);
    const scriptReady = Boolean(script);

    return {
      home: section === "home" ? "current" : materialsReady || geometryReady || simulationReady ? "complete" : "upcoming",
      materials: section === "materials" ? "current" : materialsReady ? "complete" : "upcoming",
      geometry: section === "geometry" ? "current" : geometryReady ? "complete" : materialsReady ? "upcoming" : "upcoming",
      simulation: section === "simulation" ? "current" : simulationReady ? "complete" : geometryReady ? "upcoming" : "upcoming",
      runs: section === "runs" ? "current" : runReady ? "complete" : simulationReady ? "upcoming" : "upcoming",
      results: section === "results" ? "current" : resultReady ? "complete" : runReady ? "upcoming" : "upcoming",
      scripts: section === "scripts" ? "current" : scriptReady ? "complete" : "upcoming",
    };
  }, [geometry.layers.length, materials.length, result?.summary, runs.length, script, section, simulation.project_name, simulation.wavelength_nm]);

  const refreshWorkspace = async () => {
    const [environmentResponse, materialsResponse, presetsResponse, projectsResponse, runsResponse, labsResponse] = await Promise.all([
      api.environment(),
      api.materials(),
      api.geometryPresets(),
      api.projects(),
      api.runs(),
      api.labs(),
    ]);
    setEnvironment(environmentResponse);
    setMaterials(materialsResponse);
    setPresets(presetsResponse);
    setProjects(projectsResponse);
    setRuns(runsResponse);
    setLabs(labsResponse);
    setSelectedMaterialId((current) => current ?? materialsResponse[0]?.id);
  };

  const refreshEnvironment = async () => {
    const environmentResponse = await api.environment();
    setEnvironment(environmentResponse);
  };

  useEffect(() => {
    refreshWorkspace().catch((error: Error) => console.error(error));
  }, []);

  useEffect(() => {
    const poll = window.setInterval(() => api.labs().then(setLabs).catch((error: Error) => console.error(error)), 1500);
    return () => window.clearInterval(poll);
  }, []);

  useEffect(() => {
    const poll = window.setInterval(() => {
      refreshEnvironment().catch((error: Error) => console.error(error));
    }, 5000);
    return () => window.clearInterval(poll);
  }, []);

  useEffect(() => {
    api.validateGeometry(geometry).then(setValidation).catch((error: Error) => console.error(error));
  }, [geometry]);

  useEffect(() => {
    if (!selectedRunId) return;
    const poll = window.setInterval(async () => {
      try {
        const [runResponse, logResponse] = await Promise.all([api.run(selectedRunId), api.runLogs(selectedRunId)]);
        setRuns((current) => current.map((run) => (run.id === runResponse.id ? runResponse : run)));
        setLogs(logResponse.content);
        if (runResponse.status === "done") {
          const resultPayload = await api.result(selectedRunId);
          setResult(resultPayload);
        }
      } catch (error) {
        console.error(error);
      }
    }, 1200);
    return () => window.clearInterval(poll);
  }, [selectedRunId]);

  useEffect(() => {
    startTransition(() => {
      api.exportScript(geometry, simulation)
        .then((response) => setScript(response.script))
        .catch((error: Error) => console.error(error));
    });
  }, [geometry, simulation]);

  const inspector = useMemo(
    () => (
      <>
        <Panel title="Current study" eyebrow="Selection">
          <div className="space-y-3 text-sm">
            <div className="flex items-center justify-between">
              <span>Project</span>
              <span>{simulation.project_name}</span>
            </div>
            <div className="flex items-center justify-between">
              <span>Layers</span>
              <span>{geometry.layers.length}</span>
            </div>
            <div className="flex items-center justify-between">
              <span>Outer radius</span>
              <span>{geometry.layers[geometry.layers.length - 1]?.radius_um.toFixed(2)} um</span>
            </div>
            <div className="flex items-center justify-between">
              <span>Last run</span>
              <span>{selectedRun ? shortDate(selectedRun.updated_at) : "None"}</span>
            </div>
          </div>
        </Panel>
        <Panel title="Workflow overview" eyebrow="Studio">
          <ol className="space-y-3 text-sm text-[color:var(--muted)]">
            <li>1. Curate materials and pin favorites.</li>
            <li>2. Build the concentric circular stack.</li>
            <li>3. Apply smart defaults and sweeps.</li>
            <li>4. Preview the generated NumBAT script.</li>
            <li>5. Run, inspect results, and export artifacts.</li>
          </ol>
        </Panel>
      </>
    ),
    [geometry.layers, selectedRun, simulation.project_name],
  );

  const saveProject = async () => {
    const payload = {
      id: activeProjectId,
      name: simulation.project_name,
      tags: ["circular", "fiber"],
      notes: simulation.notes,
      geometry,
      simulation,
      pinned_material_ids: compareIds,
      custom_materials: materials.filter((material) => material.custom),
    };
    const record = await api.saveProject(payload);
    setActiveProjectId(record.id);
    refreshWorkspace().catch((error: Error) => console.error(error));
  };

  const loadProject = async (id: string) => {
    const project = await api.project(id);
    setActiveProjectId(project.id);
    setGeometry(project.geometry);
    setSimulation(project.simulation);
    setCompareIds(project.pinned_material_ids);
    setSection("geometry");
  };

  const exportProject = async (id: string) => {
    const payload = await api.exportProject(id);
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${id}.json`;
    anchor.click();
    URL.revokeObjectURL(url);
  };

  const createRun = async () => {
    const run = await api.createRun({ project_id: activeProjectId, geometry, simulation });
    setSelectedRunId(run.id);
    setSection("runs");
    refreshWorkspace().catch((error: Error) => console.error(error));
  };

  const rerun = async (id: string) => {
    const run = await api.rerun(id);
    setSelectedRunId(run.id);
    refreshWorkspace().catch((error: Error) => console.error(error));
  };

  const cancelRun = async (id: string) => {
    await api.cancelRun(id);
    refreshWorkspace().catch((error: Error) => console.error(error));
  };

  const cancelLab = async (id: string) => {
    await api.cancelLab(id);
    api.labs().then(setLabs).catch((error: Error) => console.error(error));
  };

  const createConvergence = async () => {
    await api.createConvergence({ project_id: activeProjectId, name: `${simulation.project_name} · Mesh convergence`, geometry, simulation, factors: [1, 1.5, 2], max_workers: labWorkers });
    setSection("lab");
    refreshWorkspace().catch((error: Error) => console.error(error));
  };

  const createLab = async () => {
    await api.createLab({ project_id: activeProjectId, name: `${simulation.project_name} · SBS Lab`, geometry, simulation, sweeps: simulation.sweeps, max_workers: labWorkers });
    setSection("lab");
    refreshWorkspace().catch((error: Error) => console.error(error));
  };

  const duplicateMaterial = async (id: string) => {
    await fetch(`/api/materials/${id}/duplicate`, { method: "POST" });
    refreshWorkspace().catch((error: Error) => console.error(error));
  };

  const saveCustomMaterial = async (material: Pick<MaterialRecord, "name" | "category" | "tags" | "source" | "notes" | "favorite" | "metadata">) => {
    await api.saveMaterial(material);
    refreshWorkspace().catch((error: Error) => console.error(error));
  };

  const toggleCompare = (id: string) => {
    setCompareIds((current) => (current.includes(id) ? current.filter((item) => item !== id) : [...current, id].slice(-3)));
  };

  const applyPreset = (preset: GeometryPreset) => {
    setGeometry(preset.geometry);
  };

  const applySmartDefaults = async (studyType: string, emphasis: string) => {
    const defaults = await api.smartDefaults(studyType, emphasis);
    setSimulation((current) => ({ ...defaults, project_name: current.project_name }));
    setSection("simulation");
  };

  const duplicateProject = async (id: string) => {
    const project = await api.duplicateProject(id);
    setActiveProjectId(project.id);
    refreshWorkspace().catch((error: Error) => console.error(error));
  };

  const detachProject = () => {
    setActiveProjectId(undefined);
  };

  const importProject = async (file: File) => {
    const text = await file.text();
    const payload = JSON.parse(text) as Omit<ProjectRecord, "id" | "created_at" | "updated_at" | "run_history">;
    const project = await api.importProject(payload);
    setActiveProjectId(project.id);
    refreshWorkspace().catch((error: Error) => console.error(error));
  };

  const renderSection = () => {
    switch (section) {
      case "home":
        return <HomePage environment={environment} projects={projects} runs={runs} onGoToSection={setSection} hasActiveProject={Boolean(activeProjectId)} />;
      case "materials":
        return (
          <MaterialLibrary
            materials={materials}
            selectedMaterialId={selectedMaterialId}
            compareIds={compareIds}
            onSelectMaterial={setSelectedMaterialId}
            onToggleCompare={toggleCompare}
            onDuplicate={duplicateMaterial}
            onSaveCustom={saveCustomMaterial}
          />
        );
      case "geometry":
        return (
          <div className="space-y-5">
            <CircularFiberStudio
              geometry={geometry}
              materials={materials}
              presets={presets}
              validation={validation}
              onSelectPreset={applyPreset}
              onUpdateGeometry={setGeometry}
            />
            <ProfileImport
              onUseGeometry={(imported) => {
                setGeometry(imported);
                refreshWorkspace().catch((error: Error) => console.error(error));
              }}
            />
          </div>
        );
      case "simulation":
        return <SimulationSetup simulation={simulation} onChange={setSimulation} onSmartDefaults={applySmartDefaults} />;
      case "lab":
        return <SbsLab labs={labs} sweeps={simulation.sweeps} workerCount={labWorkers} baseResolution={simulation.mesh.radial_resolution} onWorkerCount={setLabWorkers} onRun={createLab} onCancel={cancelLab} onConvergence={createConvergence} />;
      case "runs":
        return (
          <RunCenter
            runs={runs}
            selectedRun={selectedRun}
            script={script}
            logs={logs}
            onCreateRun={createRun}
            onRefreshScript={() => api.exportScript(geometry, simulation).then((response) => setScript(response.script))}
            onSelectRun={setSelectedRunId}
            onRerun={rerun}
            onCancel={cancelRun}
          />
        );
      case "results":
        return <ResultsViewer result={result} />;
      case "projects":
        return <ProjectManager projects={projects} onLoad={loadProject} onSave={saveProject} onExport={exportProject} onDuplicate={duplicateProject} onImport={importProject} />;
      case "scripts":
        return script ? (
          <Panel title="Script Export" eyebrow="Human-Readable Python">
            <CodeViewer code={script} />
          </Panel>
        ) : (
          <EmptyState title="No script yet" body="Adjust geometry or simulation to generate a fresh NumBAT run script." />
        );
      default:
        return null;
    }
  };

  return (
    <AppShell
      section={section}
      onSectionChange={setSection}
      theme={theme}
      onThemeChange={setTheme}
      environment={environment}
      inspector={inspector}
      studyName={simulation.project_name}
      activeProjectName={activeProject?.name}
      onOpenProjects={() => setSection("projects")}
      onDetachProject={detachProject}
      workflowStates={workflowStates}
    >
      {renderSection()}
    </AppShell>
  );
}
