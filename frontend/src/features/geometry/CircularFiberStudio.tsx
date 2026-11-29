import { useMemo, useState } from "react";

import { Panel } from "../../components/common/Panel";
import type { FiberGeometry, GeometryPreset, GeometryValidationResponse, MaterialRecord } from "../../types/api";
import { FiberPreview } from "./FiberPreview";
import {
  appendLayer,
  buildFormulaProfile,
  defaultMaterialId,
  duplicateLayer,
  generateBraggFiber,
  generateCoatedTelecomFiber,
  generateHollowCoreRadial,
  generateWFiber,
  insertRingAfter,
  removeLayer,
  reorderLayers,
  type FormulaProfileConfig,
  type GeneratorLibraryConfig,
} from "./profileBuilders";

interface Props {
  geometry: FiberGeometry;
  materials: MaterialRecord[];
  presets: GeometryPreset[];
  validation?: GeometryValidationResponse;
  onSelectPreset: (preset: GeometryPreset) => void;
  onUpdateGeometry: (geometry: FiberGeometry) => void;
}

function SectionHeader({ eyebrow, title, body }: { eyebrow: string; title: string; body: string }) {
  return (
    <div className="space-y-1">
      <p className="text-xs uppercase tracking-[0.24em] text-[color:var(--muted)]">{eyebrow}</p>
      <h3 className="text-lg font-semibold text-[color:var(--text)]">{title}</h3>
      <p className="text-sm leading-6 text-[color:var(--muted)]">{body}</p>
    </div>
  );
}

function FieldNote({ children }: { children: string }) {
  return <p className="text-xs leading-5 text-[color:var(--muted)]">{children}</p>;
}

export function CircularFiberStudio({ geometry, materials, presets, validation, onSelectPreset, onUpdateGeometry }: Props) {
  const materialOptions = useMemo(
    () =>
      materials.map((material) => ({
        id: material.id,
        name: material.name,
      })),
    [materials],
  );

  const [generatorConfig, setGeneratorConfig] = useState<GeneratorLibraryConfig>(() => ({
    coreRadiusUm: 4.1,
    innerCladdingRadiusUm: 62.5,
    outerRadiusUm: 72.5,
    shellPairs: 5,
    shellHighThicknessUm: 0.85,
    shellLowThicknessUm: 1.15,
    coreMaterialId: defaultMaterialId(materials, ["germania_doped_silica", "silica_fused"]),
    claddingMaterialId: defaultMaterialId(materials, ["silica_fused"]),
    trenchMaterialId: defaultMaterialId(materials, ["fluorine_doped_silica", "silica_fused"]),
    coatingMaterialId: defaultMaterialId(materials, ["polyimide_coating", "PMMA", "silica_fused"]),
    shellHighMaterialId: defaultMaterialId(materials, ["As2S3_2021_Poulton", "germania_doped_silica", "silica_fused"]),
    shellLowMaterialId: defaultMaterialId(materials, ["silica_fused", "air"]),
    airMaterialId: defaultMaterialId(materials, ["air"]),
  }));
  const [formulaConfig, setFormulaConfig] = useState<FormulaProfileConfig>(() => ({
    name: "Formula Radial Stack",
    coreRadiusUm: 5,
    coreMaterialId: defaultMaterialId(materials, ["germania_doped_silica", "silica_fused"]),
    shellThicknessesCsv: "1.0, 1.4, 0.9, 1.8",
    explicitRadiiCsv: "",
    periodCount: 3,
    chirpFactor: 0.08,
    alternatingMaterialA: defaultMaterialId(materials, ["silica_fused"]),
    alternatingMaterialB: defaultMaterialId(materials, ["fluorine_doped_silica", "air"]),
    capMaterialId: defaultMaterialId(materials, ["silica_fused"]),
  }));

  const totalVisibleLayers = geometry.layers.filter((layer) => layer.visible).length;

  return (
    <div className="space-y-5">
      <div className="grid gap-5 xl:grid-cols-[1.1fr_0.9fr]">
        <Panel title="Circular Fiber Builder" eyebrow="Multilayer Radial Stack">
          <div className="space-y-5">
            <SectionHeader
              eyebrow="Preset Library"
              title="Start from a real radial family"
              body="Use a known circular profile as a launch point, then modify one physical feature at a time and re-check modal confinement."
            />
            <div className="grid gap-3 lg:grid-cols-3">
              {presets.map((preset) => (
                <button
                  key={preset.id}
                  onClick={() => onSelectPreset(preset)}
                  className="rounded-[22px] border border-white/10 bg-white/5 p-4 text-left transition hover:-translate-y-0.5 hover:bg-white/10"
                >
                  <p className="text-xs uppercase tracking-[0.24em] text-[color:var(--muted)]">Preset</p>
                  <p className="mt-2 text-base font-semibold text-[color:var(--text)]">{preset.label}</p>
                  <p className="mt-2 text-sm leading-6 text-[color:var(--muted)]">{preset.description}</p>
                </button>
              ))}
            </div>

            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => onUpdateGeometry(appendLayer(geometry, defaultMaterialId(materials, ["silica_fused"])))}
                className="rounded-full border border-white/10 bg-accent-500/15 px-4 py-2 text-sm text-[color:var(--accent-text)] hover:bg-accent-500/25"
              >
                Add shell
              </button>
              <button
                onClick={() => onUpdateGeometry(insertRingAfter(geometry, 0, defaultMaterialId(materials, ["fluorine_doped_silica", "silica_fused"]))) }
                className="rounded-full border border-cyan-300/20 bg-cyan-300/10 px-4 py-2 text-sm text-[color:var(--accent-text)] hover:bg-cyan-300/20"
              >
                Insert ring after core
              </button>
              <button
                onClick={() =>
                  onUpdateGeometry({
                    ...geometry,
                    layers: geometry.layers.map((layer, index) => ({ ...layer, visible: index < 8 })),
                  })
                }
                className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm hover:bg-white/10"
              >
                Focus first 8 layers
              </button>
              <button
                onClick={() =>
                  onUpdateGeometry({
                    ...geometry,
                    layers: geometry.layers.map((layer) => ({ ...layer, visible: true })),
                  })
                }
                className="rounded-full border border-white/10 bg-white/5 px-4 py-2 text-sm hover:bg-white/10"
              >
                Show all layers
              </button>
            </div>

            <div className="rounded-2xl border border-white/10 bg-black/10 p-4 text-sm leading-6 text-[color:var(--muted)]">
              Layers are ordered from the axis outward. A layer's outer radius must exceed the preceding radius; its physical thickness is their difference. A ring inserted after the core is a controlled way to test an index or acoustic-impedance discontinuity before the cladding.
            </div>

            <div className="rounded-[28px] border border-white/10 bg-[radial-gradient(circle_at_top,rgba(56,189,248,0.08),transparent_45%),rgba(255,255,255,0.04)] p-4">
              <div className="mb-4 flex items-end justify-between">
                <div>
                  <p className="text-xs uppercase tracking-[0.24em] text-[color:var(--muted)]">Editing Surface</p>
                  <h3 className="mt-2 text-lg font-semibold">{geometry.name}</h3>
                </div>
                <div className="rounded-2xl border border-white/10 bg-black/20 px-3 py-2 text-right text-sm">
                  <div>{geometry.layers.length} layers total</div>
                  <div className="text-[color:var(--muted)]">{totalVisibleLayers} visible in preview</div>
                </div>
              </div>
              <div className="space-y-3">
                {geometry.layers.map((layer, index) => (
                  <div
                    key={layer.id}
                    className="grid gap-3 rounded-[24px] border border-white/10 bg-black/10 p-4 xl:grid-cols-[88px_1.1fr_1fr_120px_84px_220px]"
                  >
                    <div className="space-y-2">
                      <p className="text-xs uppercase tracking-[0.2em] text-[color:var(--muted)]">Shell {index + 1}</p>
                      <p className="truncate font-mono text-[10px] text-[color:var(--accent-text)]" title={layer.id}>ID: {layer.id}</p>
                      <label className="flex items-center gap-2 text-sm">
                        <input
                          type="checkbox"
                          checked={layer.visible}
                          onChange={(event) => {
                            const layers = [...geometry.layers];
                            layers[index] = { ...layer, visible: event.target.checked };
                            onUpdateGeometry({ ...geometry, layers });
                          }}
                        />
                        Show
                      </label>
                    </div>

                    <div className="space-y-2">
                      <label className="text-xs uppercase tracking-[0.2em] text-[color:var(--muted)]">Name</label>
                      <input
                        value={layer.name}
                        onChange={(event) => {
                          const layers = [...geometry.layers];
                          layers[index] = { ...layer, name: event.target.value };
                          onUpdateGeometry({ ...geometry, layers });
                        }}
                        className="w-full rounded-xl bg-black/20 px-3 py-2 outline-none ring-1 ring-white/10 focus:ring-accent-300"
                      />
                    </div>

                    <div className="space-y-2">
                      <label className="text-xs uppercase tracking-[0.2em] text-[color:var(--muted)]">Material</label>
                      <select
                        value={layer.material_id}
                        onChange={(event) => {
                          const layers = [...geometry.layers];
                          layers[index] = { ...layer, material_id: event.target.value };
                          onUpdateGeometry({ ...geometry, layers });
                        }}
                        className="w-full rounded-xl bg-black/20 px-3 py-2 outline-none ring-1 ring-white/10 focus:ring-accent-300"
                      >
                        {materialOptions.map((material) => (
                          <option key={material.id} value={material.id}>
                            {material.name}
                          </option>
                        ))}
                      </select>
                      <FieldNote>Sets refractive index, density, stiffness, and photoelastic response; changing it can alter both optical and acoustic confinement.</FieldNote>
                    </div>

                    <div className="space-y-2">
                      <label className="text-xs uppercase tracking-[0.2em] text-[color:var(--muted)]">Outer radius (um)</label>
                      <input
                        type="number"
                        min="0.01"
                        step="0.01"
                        value={layer.radius_um}
                        onChange={(event) => {
                          const layers = [...geometry.layers];
                          layers[index] = { ...layer, radius_um: Number(event.target.value) };
                          onUpdateGeometry({ ...geometry, layers });
                        }}
                        className="w-full rounded-xl bg-black/20 px-3 py-2 outline-none ring-1 ring-white/10 focus:ring-accent-300"
                      />
                      <FieldNote>Moves this boundary. Later radii must remain larger; a thin shell needs sufficient mesh resolution.</FieldNote>
                    </div>

                    <div className="space-y-2">
                      <label className="text-xs uppercase tracking-[0.2em] text-[color:var(--muted)]">Color</label>
                      <input
                        type="color"
                        value={layer.color}
                        onChange={(event) => {
                          const layers = [...geometry.layers];
                          layers[index] = { ...layer, color: event.target.value };
                          onUpdateGeometry({ ...geometry, layers });
                        }}
                        className="h-11 w-full rounded-xl bg-transparent"
                      />
                    </div>

                    <div className="flex flex-wrap gap-2 self-end">
                      <button
                        onClick={() => onUpdateGeometry(reorderLayers(geometry, index, index - 1))}
                        className="rounded-full border border-white/10 bg-white/5 px-3 py-2 text-xs hover:bg-white/10"
                      >
                        Inward
                      </button>
                      <button
                        onClick={() => onUpdateGeometry(reorderLayers(geometry, index, index + 1))}
                        className="rounded-full border border-white/10 bg-white/5 px-3 py-2 text-xs hover:bg-white/10"
                      >
                        Outward
                      </button>
                      <button
                        onClick={() => onUpdateGeometry(duplicateLayer(geometry, index))}
                        className="rounded-full border border-white/10 bg-white/5 px-3 py-2 text-xs hover:bg-white/10"
                      >
                        Duplicate
                      </button>
                      <button
                        onClick={() => onUpdateGeometry(removeLayer(geometry, index))}
                        className="rounded-full border border-rose-400/20 bg-rose-500/10 px-3 py-2 text-xs text-rose-200 hover:bg-rose-500/20"
                      >
                        Remove
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </Panel>

        <div className="space-y-5">
          <Panel title="Cross-Section Preview" eyebrow="Live SVG">
            <FiberPreview geometry={geometry} materials={materials} />
          </Panel>
          <Panel title="Validation + Stack Summary" eyebrow="Radial Integrity">
            <div className="space-y-2">
              {validation?.warnings.length ? (
                validation.warnings.map((warning) => (
                  <div key={warning} className="rounded-2xl border border-amber-500/20 bg-amber-500/10 px-4 py-3 text-sm text-[color:var(--warning-text)]">
                    {warning}
                  </div>
                ))
              ) : (
                <div className="rounded-2xl border border-emerald-500/20 bg-emerald-500/10 px-4 py-3 text-sm text-[color:var(--positive-text)]">
                  Layer stack is radially valid and ready for simulation.
                </div>
              )}
              <div className="overflow-hidden rounded-2xl border border-white/10">
                <table className="w-full text-sm">
                  <thead className="bg-white/6 text-left text-[color:var(--muted)]">
                    <tr>
                      <th className="px-3 py-2">Layer</th>
                      <th className="px-3 py-2">Material</th>
                      <th className="px-3 py-2">Radius (um)</th>
                      <th className="px-3 py-2">Thickness (um)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {validation?.summary_rows.map((row, index) => (
                      <tr key={`${row.name}-${index}`} className="border-t border-white/10">
                        <td className="px-3 py-2">{String(row.name)}</td>
                        <td className="px-3 py-2">{String(row.material_id)}</td>
                        <td className="px-3 py-2">{String(row.radius_um)}</td>
                        <td className="px-3 py-2">{String(row.thickness_um)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </Panel>
        </div>
      </div>

      <div className="grid gap-5 xl:grid-cols-[1fr_1fr]">
        <Panel title="Generator Lab" eyebrow="Structured Fiber Families">
          <div className="space-y-5">
            <SectionHeader
              eyebrow="Profile Generators"
              title="Synthesize complex radial stacks quickly"
              body="Generate coated telecom fibers, W-fibers, Bragg shell stacks, or hollow-core style profiles, then fine-tune them shell by shell. Preserve clear index and impedance contrasts when testing a mechanism."
            />

            <div className="rounded-2xl border border-white/10 bg-black/10 p-4 text-sm leading-6 text-[color:var(--muted)]">
              Core radius sets optical confinement and effective area. Shell thicknesses set radial phase and impedance steps; more Bragg pairs can strengthen confinement but create thinner features and a larger eigenproblem.
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Core radius (um)</span>
                <input
                  type="number"
                  value={generatorConfig.coreRadiusUm}
                  onChange={(event) => setGeneratorConfig((current) => ({ ...current, coreRadiusUm: Number(event.target.value) }))}
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                />
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Inner cladding radius (um)</span>
                <input
                  type="number"
                  value={generatorConfig.innerCladdingRadiusUm}
                  onChange={(event) => setGeneratorConfig((current) => ({ ...current, innerCladdingRadiusUm: Number(event.target.value) }))}
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                />
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Outer radius (um)</span>
                <input
                  type="number"
                  value={generatorConfig.outerRadiusUm}
                  onChange={(event) => setGeneratorConfig((current) => ({ ...current, outerRadiusUm: Number(event.target.value) }))}
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                />
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Bragg shell pairs</span>
                <input
                  type="number"
                  min="1"
                  value={generatorConfig.shellPairs}
                  onChange={(event) => setGeneratorConfig((current) => ({ ...current, shellPairs: Number(event.target.value) }))}
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                />
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">High shell thickness (um)</span>
                <input
                  type="number"
                  value={generatorConfig.shellHighThicknessUm}
                  onChange={(event) => setGeneratorConfig((current) => ({ ...current, shellHighThicknessUm: Number(event.target.value) }))}
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                />
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Low shell thickness (um)</span>
                <input
                  type="number"
                  value={generatorConfig.shellLowThicknessUm}
                  onChange={(event) => setGeneratorConfig((current) => ({ ...current, shellLowThicknessUm: Number(event.target.value) }))}
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                />
              </label>
              {[
                ["coreMaterialId", "Core material"],
                ["claddingMaterialId", "Cladding material"],
                ["trenchMaterialId", "Trench / low-index material"],
                ["coatingMaterialId", "Coating material"],
                ["shellHighMaterialId", "Bragg high-index material"],
                ["shellLowMaterialId", "Bragg low-index material"],
                ["airMaterialId", "Air / void material"],
              ].map(([key, label]) => (
                <label key={key} className="space-y-2 text-sm">
                  <span className="text-[color:var(--muted)]">{label}</span>
                  <select
                    value={generatorConfig[key as keyof GeneratorLibraryConfig] as string}
                    onChange={(event) => setGeneratorConfig((current) => ({ ...current, [key]: event.target.value }))}
                    className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                  >
                    {materialOptions.map((material) => (
                      <option key={material.id} value={material.id}>
                        {material.name}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
            </div>

            <div className="grid gap-3 lg:grid-cols-2">
              <button
                onClick={() => onUpdateGeometry(generateCoatedTelecomFiber(generatorConfig))}
                className="rounded-[22px] border border-white/10 bg-white/5 p-4 text-left hover:bg-white/10"
              >
                <p className="text-sm font-semibold">Coated Telecom Fiber</p>
                <p className="mt-2 text-sm text-[color:var(--muted)]">Core, cladding, and a practical outer coating layer for packaging studies.</p>
              </button>
              <button
                onClick={() => onUpdateGeometry(generateWFiber(generatorConfig))}
                className="rounded-[22px] border border-white/10 bg-white/5 p-4 text-left hover:bg-white/10"
              >
                <p className="text-sm font-semibold">W-Fiber</p>
                <p className="mt-2 text-sm text-[color:var(--muted)]">High-index core, depressed trench, then outer cladding for dispersion control concepts.</p>
              </button>
              <button
                onClick={() => onUpdateGeometry(generateBraggFiber(generatorConfig))}
                className="rounded-[22px] border border-white/10 bg-white/5 p-4 text-left hover:bg-white/10"
              >
                <p className="text-sm font-semibold">Bragg Shell Stack</p>
                <p className="mt-2 text-sm text-[color:var(--muted)]">Alternating high and low radial shells to explore concentric photonic bandgap behavior.</p>
              </button>
              <button
                onClick={() => onUpdateGeometry(generateHollowCoreRadial(generatorConfig))}
                className="rounded-[22px] border border-white/10 bg-white/5 p-4 text-left hover:bg-white/10"
              >
                <p className="text-sm font-semibold">Hollow-Core Style</p>
                <p className="mt-2 text-sm text-[color:var(--muted)]">Air core, structured support shells, and an outer glass wall for exploratory hollow-core concepts.</p>
              </button>
            </div>
          </div>
        </Panel>

        <Panel title="Profile From Formula" eyebrow="Radial Synthesis">
          <div className="space-y-5">
            <SectionHeader
              eyebrow="Formula Builder"
              title="Build many-shell designs from numbers"
              body="Drive the geometry from explicit radii or from a thickness recipe with repeated periods, chirp, and alternating materials. Use this for controlled parametric families, not as a substitute for convergence checks."
            />

            <div className="grid gap-4 md:grid-cols-2">
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Profile name</span>
                <input
                  value={formulaConfig.name}
                  onChange={(event) => setFormulaConfig((current) => ({ ...current, name: event.target.value }))}
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                />
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Core radius (um)</span>
                <input
                  type="number"
                  value={formulaConfig.coreRadiusUm}
                  onChange={(event) => setFormulaConfig((current) => ({ ...current, coreRadiusUm: Number(event.target.value) }))}
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                />
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Core material</span>
                <select
                  value={formulaConfig.coreMaterialId}
                  onChange={(event) => setFormulaConfig((current) => ({ ...current, coreMaterialId: event.target.value }))}
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                >
                  {materialOptions.map((material) => (
                    <option key={material.id} value={material.id}>
                      {material.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Cap material</span>
                <select
                  value={formulaConfig.capMaterialId}
                  onChange={(event) => setFormulaConfig((current) => ({ ...current, capMaterialId: event.target.value }))}
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                >
                  {materialOptions.map((material) => (
                    <option key={material.id} value={material.id}>
                      {material.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="space-y-2 text-sm md:col-span-2">
                <span className="text-[color:var(--muted)]">Explicit radii list (um, optional)</span>
                <textarea
                  value={formulaConfig.explicitRadiiCsv}
                  onChange={(event) => setFormulaConfig((current) => ({ ...current, explicitRadiiCsv: event.target.value }))}
                  rows={3}
                  placeholder="5, 7.2, 9.6, 12.0, 15.8"
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                />
              </label>
              <label className="space-y-2 text-sm md:col-span-2">
                <span className="text-[color:var(--muted)]">Thickness recipe (um)</span>
                <textarea
                  value={formulaConfig.shellThicknessesCsv}
                  onChange={(event) => setFormulaConfig((current) => ({ ...current, shellThicknessesCsv: event.target.value }))}
                  rows={3}
                  placeholder="1.0, 1.4, 0.9, 1.8"
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                />
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Period count</span>
                <input
                  type="number"
                  min="1"
                  value={formulaConfig.periodCount}
                  onChange={(event) => setFormulaConfig((current) => ({ ...current, periodCount: Number(event.target.value) }))}
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                />
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Chirp factor</span>
                <input
                  type="number"
                  step="0.01"
                  value={formulaConfig.chirpFactor}
                  onChange={(event) => setFormulaConfig((current) => ({ ...current, chirpFactor: Number(event.target.value) }))}
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                />
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Alternating material A</span>
                <select
                  value={formulaConfig.alternatingMaterialA}
                  onChange={(event) => setFormulaConfig((current) => ({ ...current, alternatingMaterialA: event.target.value }))}
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                >
                  {materialOptions.map((material) => (
                    <option key={material.id} value={material.id}>
                      {material.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="space-y-2 text-sm">
                <span className="text-[color:var(--muted)]">Alternating material B</span>
                <select
                  value={formulaConfig.alternatingMaterialB}
                  onChange={(event) => setFormulaConfig((current) => ({ ...current, alternatingMaterialB: event.target.value }))}
                  className="w-full rounded-xl bg-black/20 px-3 py-2 ring-1 ring-white/10 outline-none focus:ring-accent-300"
                >
                  {materialOptions.map((material) => (
                    <option key={material.id} value={material.id}>
                      {material.name}
                    </option>
                  ))}
                </select>
              </label>
            </div>

            <div className="rounded-[24px] border border-white/10 bg-white/5 p-4 text-sm text-[color:var(--muted)]">
              Explicit radii take priority. Otherwise the builder expands the thickness recipe over the chosen period count and applies chirp progressively outward. Chirp detunes successive shell periods: it can broaden a response, but makes simple periodic-band intuition less reliable.
            </div>

            <button
              onClick={() => onUpdateGeometry(buildFormulaProfile(formulaConfig))}
              className="rounded-full border border-accent-300/30 bg-accent-500/15 px-5 py-3 text-sm font-medium text-accent-100 hover:bg-accent-500/25"
            >
              Build formula-driven profile
            </button>
          </div>
        </Panel>
      </div>
    </div>
  );
}
