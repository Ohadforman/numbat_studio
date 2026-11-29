import type { ReactNode } from "react";
import { WandSparkles } from "lucide-react";

import { Panel } from "../../components/common/Panel";
import type { SimulationConfig, SweepDefinition } from "../../types/api";

interface Props {
  simulation: SimulationConfig;
  onChange: (simulation: SimulationConfig) => void;
  onSmartDefaults: (studyType: string, emphasis: string) => void;
}

const OUTPUT_OPTIONS: Array<{ key: string; label: string; body: string }> = [
  { key: "em_mode_heatmaps_e", label: "EM E heatmaps", body: "Save optical electric-field heat maps for the leading EM modes." },
  { key: "em_mode_heatmaps_h", label: "EM H heatmaps", body: "Save magnetic-field mode heat maps. Useful, but heavier." },
  { key: "ac_mode_heatmaps", label: "AC mode heatmaps", body: "Save 2D elastic/displacement mode plots for acoustic modes." },
  { key: "ac_mode_cuts_1d", label: "AC 1D cuts", body: "Generate x, y, and diagonal 1D cuts through acoustic mode fields." },
  { key: "gain_spectrum_linear", label: "Linear spectrum", body: "Create the main SBS gain spectrum in linear units." },
  { key: "gain_spectrum_log", label: "Log spectrum", body: "Create the log-scale version for weak and strong resonances together." },
  { key: "gain_spectrum_db", label: "dB spectrum", body: "Create the dB-scaled amplification view from NumBAT." },
  { key: "gain_spectrum_zoom", label: "Peak-region zoom", body: "Generate a focused zoom around the strongest resonance window." },
  { key: "export_spectrum_csv", label: "Spectrum CSV export", body: "Write CSV tables for saved spectra so they can be reused externally." },
  { key: "write_em_field_data", label: "Raw EM field grids", body: "Write optical field grids to data files, useful but much larger." },
  { key: "write_ac_field_data", label: "Raw AC field grids", body: "Write acoustic field grids to data files for external analysis." },
];

const OUTPUT_PRESETS: Record<string, Record<string, boolean>> = {
  fast: {
    em_mode_heatmaps_e: false,
    em_mode_heatmaps_h: false,
    ac_mode_heatmaps: false,
    ac_mode_cuts_1d: false,
    gain_spectrum_linear: true,
    gain_spectrum_log: false,
    gain_spectrum_db: false,
    gain_spectrum_zoom: false,
    export_spectrum_csv: false,
    write_em_field_data: false,
    write_ac_field_data: false,
  },
  balanced: {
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
  full: {
    em_mode_heatmaps_e: true,
    em_mode_heatmaps_h: true,
    ac_mode_heatmaps: true,
    ac_mode_cuts_1d: true,
    gain_spectrum_linear: true,
    gain_spectrum_log: true,
    gain_spectrum_db: true,
    gain_spectrum_zoom: true,
    export_spectrum_csv: true,
    write_em_field_data: true,
    write_ac_field_data: true,
  },
};

function getOutputs(simulation: SimulationConfig): Record<string, boolean> {
  const value = simulation.advanced.outputs;
  return typeof value === "object" && value ? (value as Record<string, boolean>) : {};
}

function ParameterNote({ children }: { children: ReactNode }) {
  return <span className="block text-xs leading-5 text-[color:var(--muted)]">{children}</span>;
}

export function SimulationSetup({ simulation, onChange, onSmartDefaults }: Props) {
  const update = <K extends keyof SimulationConfig>(key: K, value: SimulationConfig[K]) => onChange({ ...simulation, [key]: value });
  const outputs = getOutputs(simulation);

  const updateSweep = (index: number, next: SweepDefinition) => {
    const sweeps = [...simulation.sweeps];
    sweeps[index] = next;
    onChange({ ...simulation, sweeps });
  };

  const updateOutput = (key: string, enabled: boolean) => {
    onChange({
      ...simulation,
      advanced: {
        ...simulation.advanced,
        outputs: {
          ...outputs,
          [key]: enabled,
        },
      },
    });
  };

  const applyOutputPreset = (preset: "fast" | "balanced" | "full") => {
    onChange({
      ...simulation,
      advanced: {
        ...simulation.advanced,
        outputs: OUTPUT_PRESETS[preset],
      },
    });
  };

  return (
    <div className="grid gap-5 xl:grid-cols-[1fr_0.95fr]">
      <div className="space-y-5">
        <Panel
          title="Simulation Setup"
          eyebrow="Circular Fiber Workflow"
          aside={
            <div className="flex gap-2">
              <button onClick={() => onSmartDefaults("sbs_gain", "balanced")} className="rounded-full bg-white/8 px-4 py-2 text-sm hover:bg-white/14">
                <WandSparkles size={16} className="mr-2 inline" />
                SBS defaults
              </button>
              <button onClick={() => onSmartDefaults("mode_screening", "fast")} className="rounded-full bg-white/8 px-4 py-2 text-sm hover:bg-white/14">
                Quick screen
              </button>
            </div>
          }
        >
          <div className="grid gap-3 md:grid-cols-2">
            <label className="space-y-2 text-sm">
              <span className="text-[color:var(--muted)]">Project Name</span>
              <input value={simulation.project_name} onChange={(event) => update("project_name", event.target.value)} className="field" />
            </label>
            <label className="space-y-2 text-sm">
              <span className="text-[color:var(--muted)]">Wavelength (nm)</span>
              <input type="number" value={simulation.wavelength_nm} onChange={(event) => update("wavelength_nm", Number(event.target.value))} className="field" />
              <ParameterNote>Sets optical frequency and material indices. Sweep it when comparing operating bands or phase matching.</ParameterNote>
            </label>
            <label className="space-y-2 text-sm">
              <span className="text-[color:var(--muted)]">EM Modes</span>
              <input type="number" value={simulation.em_modes} onChange={(event) => update("em_modes", Number(event.target.value))} className="field" />
              <ParameterNote>Number of optical eigenmodes to solve. More modes find higher-order candidates, but increase solve time and mode-selection ambiguity.</ParameterNote>
            </label>
            <label className="space-y-2 text-sm">
              <span className="text-[color:var(--muted)]">Acoustic Modes</span>
              <input type="number" value={simulation.acoustic_modes} onChange={(event) => update("acoustic_modes", Number(event.target.value))} className="field" />
              <ParameterNote>Number of elastic resonances considered for SBS. Increase only until the gain region and relevant symmetry are covered.</ParameterNote>
            </label>
            <label className="space-y-2 text-sm">
              <span className="text-[color:var(--muted)]">Pump Mode</span>
              <input type="number" value={simulation.pump_mode} onChange={(event) => update("pump_mode", Number(event.target.value))} className="field" />
            </label>
            <label className="space-y-2 text-sm">
              <span className="text-[color:var(--muted)]">Stokes Mode</span>
              <input type="number" value={simulation.stokes_mode} onChange={(event) => update("stokes_mode", Number(event.target.value))} className="field" />
              {simulation.stokes_mode !== simulation.pump_mode ? (
                <ParameterNote>Differs from the pump mode: in a circular fibre modes 0/1 are usually the two polarisations of the fundamental, so this is a cross-polarised/intermodal gain (typically tiny). Set equal to the pump for standard backward SBS.</ParameterNote>
              ) : null}
            </label>
            <label className="space-y-2 text-sm">
              <span className="text-[color:var(--muted)]">Domain Radius (um)</span>
              <input type="number" value={simulation.domain_radius_um} onChange={(event) => update("domain_radius_um", Number(event.target.value))} className="field" />
              <ParameterNote>Computational boundary radius. Keep it outside the physical stack with enough surrounding material to avoid boundary-driven modes.</ParameterNote>
            </label>
            <label className="space-y-2 text-sm">
              <span className="text-[color:var(--muted)]">Solver</span>
              <select value={simulation.solver_backend} onChange={(event) => update("solver_backend", event.target.value)} className="field">
                <option value="petsc">PETSc</option>
                <option value="scipy">SciPy</option>
                <option value="custom">Custom</option>
              </select>
            </label>
          </div>

          <details className="mt-5 rounded-[22px] border border-white/10 bg-white/5 p-4" open>
            <summary className="cursor-pointer text-sm font-medium">Advanced controls</summary>
            <div className="mt-4 grid gap-3 md:grid-cols-3">
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Radial resolution</span>
                <input
                  type="number"
                  value={simulation.mesh.radial_resolution}
                  onChange={(event) =>
                    onChange({ ...simulation, mesh: { ...simulation.mesh, radial_resolution: Number(event.target.value) } })
                  }
                  className="field"
                />
                <ParameterNote>Sets the NumBAT mesh: about R/10 elements across the thinnest layer (core diameter for a standard fibre) and a far-field element of 12/R of the domain width. Doubling R halves every element. Use “Check mesh convergence” in the Lab before trusting gain values.</ParameterNote>
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Boundary padding (um)</span>
                <input
                  type="number"
                  value={simulation.mesh.boundary_padding_um}
                  onChange={(event) =>
                    onChange({ ...simulation, mesh: { ...simulation.mesh, boundary_padding_um: Number(event.target.value) } })
                  }
                  className="field"
                />
                <ParameterNote>Extra region between the outer stack and boundary. More padding reduces boundary influence but raises the mesh size.</ParameterNote>
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">SBS solve cladding radius (um)</span>
                <input
                  type="number"
                  placeholder="full geometry"
                  value={simulation.advanced.solve_cladding_radius_um === undefined || simulation.advanced.solve_cladding_radius_um === null ? "" : String(simulation.advanced.solve_cladding_radius_um)}
                  onChange={(event) => {
                    const { solve_cladding_radius_um: _removed, ...rest } = simulation.advanced;
                    onChange({ ...simulation, advanced: event.target.value === "" ? rest : { ...rest, solve_cladding_radius_um: Number(event.target.value) } });
                  }}
                  className="field"
                />
                <ParameterNote>Truncates the stack at this radius for the solve. A full 125 um cladding has an extremely dense acoustic spectrum that hides the core-guided mode; ~4-5 core radii (e.g. 20 um for SMF-28) gave gains within 1.6% of 30 um in validation runs. Sweep it in the Lab to confirm for your design.</ParameterNote>
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Acoustic band scan windows</span>
                <input
                  type="number"
                  min={1}
                  value={Number(simulation.advanced.ac_scan_max_windows ?? 8)}
                  onChange={(event) => onChange({ ...simulation, advanced: { ...simulation.advanced, ac_scan_max_windows: Math.max(1, Number(event.target.value)) } })}
                  className="field"
                />
                <ParameterNote>Acoustic solves step through the guided band (core to cladding sound speed) and keep the strongest mode. More windows cover more of the band on fine meshes at extra cost; 1 = single solve.</ParameterNote>
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Polynomial order</span>
                <input
                  type="number"
                  value={simulation.mesh.polynomial_order}
                  onChange={(event) =>
                    onChange({ ...simulation, mesh: { ...simulation.mesh, polynomial_order: Number(event.target.value) } })
                  }
                  className="field"
                />
                <ParameterNote>Finite-element interpolation order. Higher order can improve smooth fields, but costs memory and does not replace adequate mesh density.</ParameterNote>
              </label>
            </div>
          </details>
        </Panel>

        <Panel title="Output Products" eyebrow="Choose What This Run Generates">
          <p className="text-sm leading-6 text-[color:var(--muted)]">For screening sweeps, save only the spectrum and summary. Add field maps for shortlisted cases; raw grids can dominate storage and I/O.</p>
          <div className="flex flex-wrap gap-2">
            <button onClick={() => applyOutputPreset("fast")} className="rounded-full bg-white/8 px-4 py-2 text-sm hover:bg-white/14">
              Fast run
            </button>
            <button onClick={() => applyOutputPreset("balanced")} className="rounded-full bg-white/8 px-4 py-2 text-sm hover:bg-white/14">
              Balanced visuals
            </button>
            <button onClick={() => applyOutputPreset("full")} className="rounded-full bg-accent-500/20 px-4 py-2 text-sm text-accent-100 hover:bg-accent-500/30">
              Everything possible
            </button>
          </div>

          <div className="mt-4 grid gap-3 xl:grid-cols-2">
            {OUTPUT_OPTIONS.map((option) => (
              <label key={option.key} className="flex items-start gap-3 rounded-[22px] border border-white/10 bg-white/5 px-4 py-4">
                <input
                  type="checkbox"
                  checked={Boolean(outputs[option.key])}
                  onChange={(event) => updateOutput(option.key, event.target.checked)}
                  className="mt-1 h-4 w-4 rounded border-white/20 bg-black/30"
                />
                <div>
                  <p className="font-medium">{option.label}</p>
                  <p className="mt-1 text-sm text-[color:var(--muted)]">{option.body}</p>
                </div>
              </label>
            ))}
          </div>
        </Panel>
      </div>

      <Panel title="Parameter Sweeps" eyebrow="Study Design">
        <div className="space-y-3">
          <p className="text-sm leading-6 text-[color:var(--muted)]">Use one axis first to establish convergence and a physical trend. Every additional axis multiplies the run count, so reserve full Cartesian studies for a narrowed design range.</p>
          {simulation.sweeps.map((sweep, index) => (
            <div key={`${sweep.parameter}-${index}`} className="rounded-[22px] border border-white/10 bg-white/5 p-4">
              <div className="grid gap-3 md:grid-cols-2">
                <input value={sweep.parameter} onChange={(event) => updateSweep(index, { ...sweep, parameter: event.target.value })} className="field" />
                <input
                  value={sweep.values.join(", ")}
                  onChange={(event) => updateSweep(index, { ...sweep, values: event.target.value.split(",").map((value) => value.trim()) })}
                  className="field"
                />
              </div>
            </div>
          ))}
          <button
            onClick={() =>
              onChange({
                ...simulation,
                sweeps: [...simulation.sweeps, { parameter: "core_radius", values: [3, 4, 5], label: "Core radius sweep" }],
              })
            }
            className="rounded-full bg-accent-500/20 px-4 py-2 text-sm text-accent-100 hover:bg-accent-500/30"
          >
            Add sweep definition
          </button>
          <div className="rounded-2xl border border-white/10 bg-black/10 p-3 text-xs leading-5 text-[color:var(--muted)]">
            <p><span className="text-[color:var(--text)]">Supported axes:</span> wavelength, core_radius, domain_radius, em_modes, acoustic_modes, and radial_resolution.</p>
            <p className="mt-2">For a layer, use <code>layer:&lt;layer-id&gt;:radius</code>, <code>layer:&lt;layer-id&gt;:thickness</code>, or <code>layer:&lt;layer-id&gt;:material</code>—for example <code>layer:ring_after_core:thickness</code>. Thickness changes shift all following boundaries outward, preserving their thicknesses.</p>
          </div>
        </div>
      </Panel>
    </div>
  );
}
