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
  ProfileImportResponse,
  SimulationConfig,
  SweepDefinition,
} from "../types/api";

const headers = {
  "Content-Type": "application/json",
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, { ...init, headers: { ...headers, ...(init?.headers ?? {}) } });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed for ${path}`);
  }
  return (await response.json()) as T;
}

export const api = {
  environment: () => request<EnvironmentStatus>("/api/environment/status"),
  materials: () => request<MaterialRecord[]>("/api/materials"),
  saveMaterial: (payload: Partial<MaterialRecord>) =>
    request<MaterialRecord>("/api/materials", { method: "POST", body: JSON.stringify(payload) }),
  compareMaterials: (ids: string[]) => request(`/api/materials/compare/${ids.join(",")}`),
  geometryPresets: () => request<GeometryPreset[]>("/api/geometry/presets"),
  validateGeometry: (payload: FiberGeometry) =>
    request<GeometryValidationResponse>("/api/geometry/validate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  importProfile: (payload: { text: string; name: string; fiber_diameter_um: number; rings: number; cladding_index: number; velocity_scale: number; preform_radius?: number | null; write_materials?: boolean }) =>
    request<ProfileImportResponse>("/api/geometry/import-profile", { method: "POST", body: JSON.stringify(payload) }),
  smartDefaults: (studyType: string, emphasis: string) =>
    request<SimulationConfig>("/api/simulation/smart-defaults", {
      method: "POST",
      body: JSON.stringify({ study_type: studyType, emphasis }),
    }),
  projects: () => request<ProjectSummary[]>("/api/projects"),
  project: (id: string) => request<ProjectRecord>(`/api/projects/${id}`),
  saveProject: (payload: Omit<ProjectRecord, "id" | "created_at" | "updated_at" | "run_history"> & { id?: string }) =>
    request<ProjectRecord>(payload.id ? `/api/projects/${payload.id}` : "/api/projects", {
      method: payload.id ? "PUT" : "POST",
      body: JSON.stringify(payload),
    }),
  duplicateProject: (id: string) => request<ProjectRecord>(`/api/projects/${id}/duplicate`, { method: "POST" }),
  importProject: (payload: Omit<ProjectRecord, "id" | "created_at" | "updated_at" | "run_history">) =>
    request<ProjectRecord>("/api/projects/import", { method: "POST", body: JSON.stringify(payload) }),
  exportProject: (id: string) => request(`/api/projects/${id}/export`),
  runs: () => request<RunRecord[]>("/api/runs"),
  createRun: (payload: { project_id?: string; geometry: FiberGeometry; simulation: SimulationConfig; preview_only?: boolean }) =>
    request<RunRecord>("/api/runs", { method: "POST", body: JSON.stringify(payload) }),
  run: (id: string) => request<RunRecord>(`/api/runs/${id}`),
  runLogs: (id: string) => request<{ run_id: string; content: string }>(`/api/runs/${id}/logs`),
  rerun: (id: string) => request<RunRecord>(`/api/runs/${id}/rerun`, { method: "POST" }),
  cancelRun: (id: string) => request<RunRecord>(`/api/runs/${id}/cancel`, { method: "POST" }),
  labs: () => request<LabRecord[]>("/api/labs"),
  lab: (id: string) => request<LabRecord>(`/api/labs/${id}`),
  createLab: (payload: { project_id?: string; name: string; geometry: FiberGeometry; simulation: SimulationConfig; sweeps: SweepDefinition[]; max_workers: number }) =>
    request<LabRecord>("/api/labs", { method: "POST", body: JSON.stringify(payload) }),
  cancelLab: (id: string) => request<LabRecord>(`/api/labs/${id}/cancel`, { method: "POST" }),
  createConvergence: (payload: { project_id?: string; name: string; geometry: FiberGeometry; simulation: SimulationConfig; factors?: number[]; max_workers: number }) =>
    request<LabRecord>("/api/labs/convergence", { method: "POST", body: JSON.stringify(payload) }),
  result: (id: string) => request<ResultPayload>(`/api/results/${id}`),
  compareResults: (runIds: string[]) =>
    request("/api/results/compare", { method: "POST", body: JSON.stringify({ run_ids: runIds }) }),
  exportScript: (geometry: FiberGeometry, simulation: SimulationConfig) =>
    request<{ script: string }>("/api/exports/script", {
      method: "POST",
      body: JSON.stringify({ geometry, simulation }),
    }),
};
