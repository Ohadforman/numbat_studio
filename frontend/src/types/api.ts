export type ThemeMode = "light" | "dark";

export interface MaterialMatrix {
  rows: string[];
  cols: string[];
  values: Array<Array<number | string | null>>;
}

export interface MaterialMetadata {
  overview?: Record<string, unknown>;
  optical?: Record<string, unknown>;
  mechanical?: Record<string, unknown>;
  crystal?: Record<string, unknown>;
  orientations?: Record<string, unknown>;
  tensors?: Record<string, MaterialMatrix>;
  scalar_properties?: Record<string, unknown>;
  raw_json?: Record<string, unknown>;
  [key: string]: unknown;
}

export interface MaterialRecord {
  id: string;
  name: string;
  category: string;
  tags: string[];
  source?: string | null;
  notes?: string | null;
  favorite: boolean;
  custom: boolean;
  metadata: MaterialMetadata;
}

export interface FiberLayer {
  id: string;
  name: string;
  material_id: string;
  radius_um: number;
  color: string;
  visible: boolean;
}

export interface FiberGeometry {
  name: string;
  type: string;
  layers: FiberLayer[];
  show_jacket_overlay?: boolean;
}

export interface SweepDefinition {
  parameter: string;
  values: Array<string | number>;
  label?: string | null;
}

export interface SimulationConfig {
  project_name: string;
  wavelength_nm: number;
  em_modes: number;
  acoustic_modes: number;
  pump_mode: number;
  stokes_mode: number;
  domain_radius_um: number;
  mesh: {
    radial_resolution: number;
    boundary_padding_um: number;
    polynomial_order: number;
  };
  solver_backend: string;
  output_folder_name: string;
  notes?: string | null;
  advanced: Record<string, unknown>;
  sweeps: SweepDefinition[];
}

export interface GeometryPreset {
  id: string;
  label: string;
  description: string;
  geometry: FiberGeometry;
}

export interface GeometryValidationResponse {
  is_valid: boolean;
  warnings: string[];
  summary_rows: Array<Record<string, string | number>>;
  outer_radius_um: number;
  annotations: Array<Record<string, string | number>>;
}

export interface ProjectSummary {
  id: string;
  name: string;
  tags: string[];
  notes?: string | null;
  updated_at: string;
}

export interface ProjectRecord extends ProjectSummary {
  created_at: string;
  geometry: FiberGeometry;
  simulation: SimulationConfig;
  pinned_material_ids: string[];
  custom_materials: MaterialRecord[];
  run_history: string[];
}

export interface RunRecord {
  id: string;
  project_id?: string | null;
  status: string;
  created_at: string;
  updated_at: string;
  project_name: string;
  output_dir: string;
  script_path: string;
  log_path: string;
  result_path?: string | null;
  geometry: FiberGeometry;
  simulation: SimulationConfig;
  summary: Record<string, unknown>;
  error?: string | null;
  lab_id?: string | null;
}

export interface LabRecord {
  id: string;
  project_id?: string | null;
  name: string;
  status: string;
  created_at: string;
  updated_at: string;
  max_workers: number;
  total_runs: number;
  completed_runs: number;
  failed_runs: number;
  cancelled_runs?: number;
  kind?: "sweep" | "convergence" | string;
  run_ids: string[];
  sweeps: SweepDefinition[];
  summary: {
    successful_runs?: number;
    failed_runs?: number;
    cancelled_runs?: number;
    axes?: string[];
    best_run?: Record<string, string | number> | null;
    top_runs?: Array<Record<string, string | number>>;
    rows?: Array<Record<string, string | number | null>>;
    convergence?: ConvergenceVerdict;
  };
  error?: string | null;
}

export interface EnvironmentStatus {
  api: string;
  workspace_ready: boolean;
  numbat: {
    installed: boolean;
    module?: string | null;
    detail: string;
  };
}

export interface ResultPayload {
  run_id?: string;
  engine?: string;
  summary?: Record<string, number | string>;
  geometry_summary?: Array<Record<string, number | string>>;
  simulation_summary?: Record<string, number | string>;
  modes?: Array<Record<string, number | string>>;
  acoustic_modes?: Array<Record<string, number | string>>;
  sweep_rows?: Array<Record<string, number | string>>;
  artifacts?: Array<Record<string, string>>;
  artifact_warnings?: string[];
  /** True when NumBAT was unavailable and placeholder numbers were produced. */
  is_synthetic?: boolean;
  /** Physics/approximation warnings that affect how results should be read. */
  warnings?: string[];
  plots?: Record<string, unknown>;
}

export interface ConvergenceStep {
  from_resolution: number;
  to_resolution: number;
  frequency_change: number | null;
  gain_change: number | null;
}

export interface ConvergenceVerdict {
  status: "converged" | "not_converged" | "insufficient_data";
  recommended_resolution?: number | null;
  steps: ConvergenceStep[];
  message: string;
  tolerances: { frequency: number; gain: number };
}

export interface ProfileImportResponse {
  geometry: FiberGeometry;
  materials: Array<{ material_id: string; delta_n: number; index: number; dopant: string; wt_percent: number; v_longitudinal_m_s: number }>;
  profile: { r_um: number[]; delta_n: number[]; stair_delta_n: number[] };
  diagnostics: Record<string, unknown> & { assumptions: string[] };
}
