import { useState } from "react";
import Plot from "react-plotly.js";
import { FileUp } from "lucide-react";

import { Panel } from "../../components/common/Panel";
import { api } from "../../services/api";
import type { FiberGeometry, ProfileImportResponse } from "../../types/api";

interface Props {
  onUseGeometry: (geometry: FiberGeometry) => void;
}

const num = (value: unknown, digits = 4) => (typeof value === "number" ? value.toPrecision(digits) : String(value ?? "—"));

/** Import a measured index profile (preform analyser / IFA export), staircase it into rings, preview, and apply. */
export function ProfileImport({ onUseGeometry }: Props) {
  const [text, setText] = useState<string>("");
  const [fileName, setFileName] = useState<string>("");
  const [diameter, setDiameter] = useState(125);
  const [rings, setRings] = useState(12);
  const [claddingIndex, setCladdingIndex] = useState(1.444);
  const [velocityScale, setVelocityScale] = useState(1);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ProfileImportResponse | null>(null);

  const analyse = async (write: boolean) => {
    if (!text) return;
    setBusy(true);
    setError(null);
    try {
      const response = await api.importProfile({
        text,
        name: fileName.replace(/\.[^.]+$/, "") || "Measured profile",
        fiber_diameter_um: diameter,
        rings,
        cladding_index: claddingIndex,
        velocity_scale: velocityScale,
        write_materials: write,
      });
      setResult(response);
      if (write) onUseGeometry(response.geometry);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setBusy(false);
    }
  };

  const d = result?.diagnostics;
  const featureRadius = typeof d?.feature_radius_um === "number" ? d.feature_radius_um : 20;

  return (
    <Panel title="Import measured index profile" eyebrow="Preform analyser / IFA data" aside={<FileUp size={18} />}>
      <div className="grid gap-3 md:grid-cols-5">
        <label className="space-y-2 text-sm md:col-span-2">
          <span className="text-[color:var(--muted)]">Profile file (radius, index)</span>
          <input
            type="file"
            accept=".txt,.csv,.dat"
            className="field"
            onChange={async (event) => {
              const file = event.target.files?.[0];
              if (!file) return;
              setFileName(file.name);
              setText(await file.text());
              setResult(null);
            }}
          />
        </label>
        <label className="space-y-2 text-sm">
          <span className="text-[color:var(--muted)]">Fibre diameter (um)</span>
          <input type="number" className="field" value={diameter} onChange={(event) => setDiameter(Number(event.target.value))} />
        </label>
        <label className="space-y-2 text-sm">
          <span className="text-[color:var(--muted)]">Rings (max 15)</span>
          <input type="number" min={2} max={15} className="field" value={rings} onChange={(event) => setRings(Math.max(2, Math.min(15, Number(event.target.value))))} />
        </label>
        <label className="space-y-2 text-sm">
          <span className="text-[color:var(--muted)]">Cladding index @1550</span>
          <input type="number" step="0.0001" className="field" value={claddingIndex} onChange={(event) => setCladdingIndex(Number(event.target.value))} />
        </label>
        <label className="space-y-2 text-sm">
          <span className="text-[color:var(--muted)]">Acoustic velocity scale</span>
          <input type="number" step="0.001" className="field" value={velocityScale} onChange={(event) => setVelocityScale(Number(event.target.value))} />
        </label>
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        <button disabled={!text || busy} onClick={() => analyse(false)} className="rounded-full border border-cyan-300/40 px-4 py-2 text-sm hover:bg-cyan-300/10 disabled:opacity-50">
          {busy ? "Analysing…" : "Preview staircase"}
        </button>
        <button disabled={!text || busy} onClick={() => analyse(true)} className="rounded-full bg-cyan-300 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-200 disabled:opacity-50">
          Create materials &amp; use this geometry
        </button>
      </div>
      {error ? <p className="mt-3 text-sm text-[color:var(--danger-text)]">{error}</p> : null}
      {result && d ? (
        <div className="mt-5 space-y-4">
          <Plot
            data={[
              { x: result.profile.r_um, y: result.profile.delta_n, type: "scatter", mode: "lines", name: "Measured (folded, scaled)", line: { color: "#38bdf8", width: 1.5 } },
              { x: result.profile.r_um, y: result.profile.stair_delta_n, type: "scatter", mode: "lines", name: `${String(d.rings_used)}-ring staircase`, line: { color: "#f97316", width: 2, shape: "hv" } },
            ]}
            layout={{
              autosize: true,
              height: 320,
              margin: { l: 64, r: 16, t: 16, b: 48 },
              paper_bgcolor: "rgba(0,0,0,0)",
              plot_bgcolor: "rgba(255,255,255,0.02)",
              font: { color: "#d6ecff" },
              xaxis: { title: { text: "r (um)" }, range: [0, featureRadius * 2], gridcolor: "rgba(255,255,255,0.08)" },
              yaxis: { title: { text: "Δn vs cladding" }, gridcolor: "rgba(255,255,255,0.08)", exponentformat: "e" },
              legend: { orientation: "h", y: 1.12, x: 0 },
            }}
            config={{ displaylogo: false, responsive: true }}
            style={{ width: "100%" }}
            useResizeHandler
          />
          <div className="grid gap-3 text-sm md:grid-cols-4">
            {[
              ["Peak Δn", num(d.peak_delta_n)],
              ["Core half-max radius", `${num(d.core_half_max_radius_um)} um`],
              ["NA / V (1550 nm)", `${num(d.numerical_aperture, 3)} / ${num(d.v_number_1550, 3)}`],
              ["Feature radius", `${num(d.feature_radius_um)} um`],
              ["Staircase RMS error", num(d.staircase_rms_delta_n, 2)],
              ["Side asymmetry (max Δn)", num(d.side_asymmetry_max_dn, 2)],
              ["Detected edge (source units)", num(d.detected_edge_radius)],
              ["Scale", `${num(d.scale_um_per_source_unit)} um / unit`],
            ].map(([label, value]) => (
              <div key={label} className="rounded-2xl border border-white/10 bg-white/5 p-3">
                <p className="text-xs text-[color:var(--muted)]">{label}</p>
                <p className="mt-1 font-mono">{value}</p>
              </div>
            ))}
          </div>
          <div className="max-h-64 overflow-auto rounded-2xl border border-white/10">
            <table className="w-full text-sm">
              <thead className="text-left text-[color:var(--muted)]">
                <tr>
                  <th className="px-3 py-2">Ring</th>
                  <th className="px-3 py-2">Outer r (um)</th>
                  <th className="px-3 py-2">Δn</th>
                  <th className="px-3 py-2">Model</th>
                  <th className="px-3 py-2">V_L (m/s)</th>
                </tr>
              </thead>
              <tbody>
                {result.geometry.layers.map((layer, index) => {
                  const material = result.materials[index];
                  return (
                    <tr key={layer.id} className="border-t border-white/10">
                      <td className="px-3 py-2">{layer.name}</td>
                      <td className="px-3 py-2 font-mono">{layer.radius_um}</td>
                      <td className="px-3 py-2 font-mono">{material.delta_n.toExponential(3)}</td>
                      <td className="px-3 py-2">{material.wt_percent.toFixed(2)} wt% {material.dopant}</td>
                      <td className="px-3 py-2 font-mono">{material.v_longitudinal_m_s}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          <ul className="list-disc space-y-1 pl-5 text-xs text-[color:var(--muted)]">
            {d.assumptions.map((item) => <li key={item}>{item}</li>)}
            <li>For SBS runs, set “SBS solve cladding radius” to about 2× the feature radius (e.g. {Math.round(featureRadius * 2.5)} um) and confirm it with a Lab sweep.</li>
          </ul>
        </div>
      ) : null}
    </Panel>
  );
}
