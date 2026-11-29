import { useMemo, useState } from "react";
import Plot from "react-plotly.js";

import { Panel } from "../../components/common/Panel";
import type { LabRecord } from "../../types/api";

const METRICS: Array<{ key: string; label: string }> = [
  { key: "peak_gain_total", label: "Peak SBS gain (total)" },
  { key: "dominant_acoustic_frequency_ghz", label: "Brillouin frequency (GHz)" },
  { key: "peak_gain_pe", label: "Peak gain: photoelastic" },
  { key: "peak_gain_mb", label: "Peak gain: moving boundary" },
];

const SERIES_COLORS = ["#38bdf8", "#f97316", "#a78bfa", "#34d399", "#f472b6", "#facc15", "#60a5fa", "#fb7185"];

const labelFor = (parameter: string) => parameter.replace(/^layer:/, "").replace(/[_:]/g, " ");

type Row = Record<string, string | number | null>;

/** Plots a Lab campaign's metric against its first sweep axis; other axes become separate series. */
export function SweepResults({ lab }: { lab: LabRecord }) {
  const rows = (lab.summary.rows ?? []) as Row[];
  const axes = lab.summary.axes ?? lab.sweeps.filter((sweep) => sweep.values.length).map((sweep) => sweep.parameter);
  const available = METRICS.filter((metric) => rows.some((row) => typeof row[metric.key] === "number"));
  const [metricKey, setMetricKey] = useState(available[0]?.key ?? "peak_gain_total");
  const [xAxis, setXAxis] = useState(axes[0]);

  const traces = useMemo(() => {
    if (!xAxis) return [];
    const others = axes.filter((axis) => axis !== xAxis);
    const groups = new Map<string, Row[]>();
    for (const row of rows) {
      const key = others.map((axis) => `${labelFor(axis)}=${row[axis]}`).join(", ") || metricKey;
      groups.set(key, [...(groups.get(key) ?? []), row]);
    }
    const numericX = rows.every((row) => typeof row[xAxis] === "number");
    return [...groups.entries()].slice(0, SERIES_COLORS.length).map(([name, groupRows], index) => {
      const ordered = numericX ? [...groupRows].sort((a, b) => Number(a[xAxis]) - Number(b[xAxis])) : groupRows;
      return {
        x: ordered.map((row) => row[xAxis]),
        y: ordered.map((row) => (typeof row[metricKey] === "number" ? row[metricKey] : null)),
        text: ordered.map((row) => String(row.run_id ?? "")),
        hovertemplate: `%{x}<br>%{y:.4g}<br>%{text}<extra>${name}</extra>`,
        type: "scatter" as const,
        mode: "lines+markers" as const,
        name,
        line: { color: SERIES_COLORS[index], width: 2 },
        marker: { size: 7 },
      };
    });
  }, [rows, axes, xAxis, metricKey]);

  if (!rows.length || !axes.length) return null;
  if (!available.length) {
    return (
      <Panel title="Sweep results" eyebrow="Metric vs parameter">
        <p className="text-sm text-[color:var(--muted)]">These runs did not report SBS gain or frequency (placeholder results are produced when NumBAT is not installed), so there is nothing physical to plot.</p>
      </Panel>
    );
  }

  return (
    <Panel title="Sweep results" eyebrow="Metric vs parameter">
      <div className="mb-3 flex flex-wrap gap-3 text-sm">
        <label className="flex items-center gap-2">
          <span className="text-[color:var(--muted)]">Metric</span>
          <select className="field" value={metricKey} onChange={(event) => setMetricKey(event.target.value)}>
            {available.map((metric) => <option key={metric.key} value={metric.key}>{metric.label}</option>)}
          </select>
        </label>
        {axes.length > 1 ? (
          <label className="flex items-center gap-2">
            <span className="text-[color:var(--muted)]">X axis</span>
            <select className="field" value={xAxis} onChange={(event) => setXAxis(event.target.value)}>
              {axes.map((axis) => <option key={axis} value={axis}>{labelFor(axis)}</option>)}
            </select>
          </label>
        ) : null}
      </div>
      <Plot
        data={traces}
        layout={{
          autosize: true,
          height: 360,
          margin: { l: 64, r: 16, t: 16, b: 52 },
          paper_bgcolor: "rgba(0,0,0,0)",
          plot_bgcolor: "rgba(255,255,255,0.02)",
          font: { color: "#d6ecff" },
          xaxis: { title: { text: labelFor(xAxis ?? "") }, gridcolor: "rgba(255,255,255,0.08)" },
          yaxis: { title: { text: METRICS.find((metric) => metric.key === metricKey)?.label ?? metricKey }, gridcolor: "rgba(255,255,255,0.08)", exponentformat: "e" },
          legend: { orientation: "h", y: 1.12, x: 0 },
          showlegend: traces.length > 1,
        }}
        config={{ displaylogo: false, responsive: true }}
        style={{ width: "100%" }}
        useResizeHandler
      />
      <div className="mt-4 max-h-72 overflow-auto rounded-2xl border border-white/10">
        <table className="w-full text-sm">
          <thead className="sticky top-0 bg-[color:var(--panel,#0b1624)] text-left text-[color:var(--muted)]">
            <tr>
              {axes.map((axis) => <th key={axis} className="px-3 py-2 capitalize">{labelFor(axis)}</th>)}
              {available.map((metric) => <th key={metric.key} className="px-3 py-2">{metric.label}</th>)}
              <th className="px-3 py-2">Run</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={String(row.run_id)} className="border-t border-white/10">
                {axes.map((axis) => <td key={axis} className="px-3 py-2">{String(row[axis])}</td>)}
                {available.map((metric) => <td key={metric.key} className="px-3 py-2 font-mono">{typeof row[metric.key] === "number" ? Number(row[metric.key]).toPrecision(5) : "—"}</td>)}
                <td className="px-3 py-2 font-mono text-xs text-[color:var(--muted)]">{String(row.run_id)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}
