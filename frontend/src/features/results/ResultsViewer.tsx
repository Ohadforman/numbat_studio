import { useEffect, useState } from "react";
import Plot from "react-plotly.js";

import { EmptyState } from "../../components/common/EmptyState";
import { Panel } from "../../components/common/Panel";
import type { ResultPayload } from "../../types/api";
import { prettyLabel } from "../../utils/format";

interface ArtifactRecord {
  name?: string;
  path?: string;
  kind?: string;
  group?: string;
  url?: string;
}

interface SpectrumPlot {
  frequency_ghz: number[];
  total: number[];
  photoelastic: number[];
  moving_boundary: number[];
  markers: Array<Record<string, number | string>>;
}

interface XYSeries {
  x: Array<number | string>;
  y: Array<number | string>;
}

interface GainComponentSeries {
  x: Array<number | string>;
  total: Array<number | string>;
  photoelastic: Array<number | string>;
  moving_boundary: Array<number | string>;
}

function numericSeries(values: Array<number | string> | undefined): number[] {
  return (values ?? []).map((value) => Number(value));
}

function SpectrumFigure({ title, spectrum, logY = false, compact = false }: { title: string; spectrum?: SpectrumPlot; logY?: boolean; compact?: boolean }) {
  if (!spectrum || spectrum.frequency_ghz.length === 0) {
    return <EmptyState title={`${title} unavailable`} body="This run did not produce a usable gain spectrum for the selected frequency range." />;
  }

  const strongestMarkers = [...spectrum.markers]
    .sort((left, right) => Number(right.gain_total) - Number(left.gain_total))
    .slice(0, compact ? 2 : 4)
    .sort((left, right) => Number(left.frequency_ghz) - Number(right.frequency_ghz));

  const annotations = strongestMarkers.map((marker, index) => ({
    x: Number(marker.frequency_ghz),
    y: Number(marker.gain_total),
    text: `m${marker.mode}`,
    yshift: -16 - (index % 2) * 12,
    showarrow: false,
    font: { size: compact ? 10 : 11, color: "#d6ecff" },
    bgcolor: "rgba(9, 18, 31, 0.86)",
    bordercolor: "rgba(214, 236, 255, 0.18)",
    borderpad: 3,
  }));

  return (
    <Plot
      data={[
        {
          x: spectrum.frequency_ghz,
          y: spectrum.total,
          type: "scatter",
          mode: "lines",
          name: "Total",
          line: { color: "#38bdf8", width: 3 },
        },
        {
          x: spectrum.frequency_ghz,
          y: spectrum.photoelastic,
          type: "scatter",
          mode: "lines",
          name: "PE",
          line: { color: "#f97316", width: 2 },
        },
        {
          x: spectrum.frequency_ghz,
          y: spectrum.moving_boundary,
          type: "scatter",
          mode: "lines",
          name: "MB",
          line: { color: "#a78bfa", width: 2 },
        },
        {
          x: spectrum.markers.map((marker) => Number(marker.frequency_ghz)),
          y: spectrum.markers.map((marker) => Number(marker.gain_total)),
          customdata: spectrum.markers.map((marker) => `m${marker.mode}`),
          type: "scatter",
          mode: "markers",
          name: "Modes",
          hovertemplate: "Mode %{customdata}<br>%{x:.6f} GHz<br>|Gain| %{y:.3e}<extra></extra>",
          marker: { color: "#e2e8f0", size: 8, symbol: "circle-open" },
        },
      ]}
      layout={{
        title: { text: title, font: { size: compact ? 13 : 16, color: "#d6ecff" } },
        autosize: true,
        paper_bgcolor: "rgba(0,0,0,0)",
        plot_bgcolor: "rgba(255,255,255,0.02)",
        font: { color: "#d6ecff" },
        legend: compact
          ? { orientation: "h", y: -0.22, x: 0, font: { size: 10 } }
          : { orientation: "h", y: 1.14, x: 0, font: { size: 11 } },
        annotations,
        margin: compact ? { l: 48, r: 16, t: 42, b: 72 } : { l: 55, r: 20, t: 60, b: 45 },
        xaxis: { title: "Frequency (GHz)", gridcolor: "rgba(255,255,255,0.12)", automargin: true },
        yaxis: {
          title: "|Gain| (1/Wm)",
          gridcolor: "rgba(255,255,255,0.12)",
          type: logY ? "log" : "linear",
          automargin: true,
        },
      }}
      style={{ width: "100%", height: compact ? "320px" : "380px" }}
      config={{ displaylogo: false, responsive: true }}
    />
  );
}

function ArtifactGallery({ artifacts }: { artifacts: ArtifactRecord[] }) {
  const imageArtifacts = artifacts.filter((artifact) => artifact.kind === "image" && artifact.url);
  const fileArtifacts = artifacts.filter((artifact) => artifact.kind !== "image" && artifact.url);

  return (
    <div className="space-y-5">
      {imageArtifacts.length > 0 ? (
        <div className="grid gap-4 xl:grid-cols-2">
          {imageArtifacts.map((artifact) => (
            <figure key={artifact.path} className="overflow-hidden rounded-[22px] border border-white/10 bg-white/5">
              <div className="flex aspect-[4/3] items-center justify-center bg-[radial-gradient(circle_at_top,rgba(56,189,248,0.14),transparent_60%),rgba(7,12,22,0.95)] p-3">
                <img
                  src={artifact.url}
                  alt={artifact.name ?? artifact.path ?? "NumBAT artifact"}
                  className="h-full w-full rounded-xl object-contain"
                  loading="lazy"
                />
              </div>
              <figcaption className="border-t border-white/10 px-4 py-3 text-sm text-[color:var(--muted)]">
                <span className="font-medium text-[color:var(--text)]">{artifact.name}</span>
                {artifact.group ? ` • ${artifact.group}` : ""}
              </figcaption>
            </figure>
          ))}
        </div>
      ) : (
        <EmptyState title="No figure gallery yet" body="This run has not generated image artifacts yet." />
      )}

      {fileArtifacts.length > 0 ? (
        <div className="rounded-[22px] border border-white/10 bg-white/5 p-4">
          <p className="mb-3 text-xs uppercase tracking-[0.22em] text-[color:var(--muted)]">Exported Data Files</p>
          <div className="space-y-2">
            {fileArtifacts.map((artifact) => (
              <a
                key={artifact.path}
                href={artifact.url}
                target="_blank"
                rel="noreferrer"
                className="flex items-center justify-between rounded-2xl border border-white/10 bg-black/10 px-4 py-3 text-sm hover:bg-black/20"
              >
                <span>{artifact.name}</span>
                <span className="text-[color:var(--muted)]">{artifact.kind}</span>
              </a>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function ResultsViewer({ result }: { result?: ResultPayload }) {
  const [compactPlots, setCompactPlots] = useState(false);

  useEffect(() => {
    const updateCompact = () => setCompactPlots(window.innerWidth < 1280);
    updateCompact();
    window.addEventListener("resize", updateCompact);
    return () => window.removeEventListener("resize", updateCompact);
  }, []);

  if (!result?.summary) {
    return <EmptyState title="No result selected" body="Choose a completed run to inspect real NumBAT spectra, mode summaries, and generated field plots." />;
  }

  const modes = result.modes ?? [];
  const acousticModes = result.acoustic_modes ?? [];
  const artifactWarnings = result.artifact_warnings ?? [];
  const plots = (result.plots ?? {}) as {
    effective_index?: XYSeries;
    beta?: XYSeries;
    acoustic_frequency?: XYSeries;
    acoustic_gain_components?: GainComponentSeries;
    gain_spectra?: SpectrumPlot;
    gain_spectra_zoom?: SpectrumPlot;
  };
  const artifacts = (result.artifacts ?? []) as ArtifactRecord[];

  const isSynthetic = result.is_synthetic ?? result.engine === "synthetic-fallback";
  const resultWarnings = result.warnings ?? [];

  return (
    <div className="space-y-5">
      {isSynthetic ? (
        <div role="alert" className="rounded-2xl border border-amber-400/60 bg-amber-500/15 px-4 py-3 text-sm text-amber-100">
          <strong className="block text-amber-300">Placeholder data, not a NumBAT simulation</strong>
          NumBAT could not be imported, so these values come from simple formulas. Fix the NumBAT installation before using them.
        </div>
      ) : null}
      {resultWarnings.filter((warning) => !isSynthetic || !warning.startsWith("NumBAT is not importable")).length ? (
        <div className="rounded-2xl border border-amber-400/40 bg-amber-500/10 px-4 py-3 text-sm">
          <strong className="block text-amber-300">Approximations in this run</strong>
          <ul className="mt-1 list-disc pl-5">
            {resultWarnings
              .filter((warning) => !isSynthetic || !warning.startsWith("NumBAT is not importable"))
              .map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
          </ul>
        </div>
      ) : null}
      <div className="grid gap-4 md:grid-cols-4">
        {Object.entries(result.summary).map(([key, value]) => (
          <Panel key={key} title={String(value)} eyebrow={prettyLabel(key)}>
            <div />
          </Panel>
        ))}
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.05fr_0.95fr]">
        <Panel title="Optical Modes" eyebrow="EM Solve">
          <div className="space-y-4">
            <div className="overflow-hidden rounded-2xl border border-white/10">
              <table className="w-full text-sm">
                <thead className="bg-white/6 text-left text-[color:var(--muted)]">
                  <tr>
                    <th className="px-3 py-2">Mode</th>
                    <th className="px-3 py-2">n_eff</th>
                    <th className="px-3 py-2">beta / m</th>
                  </tr>
                </thead>
                <tbody>
                  {modes.map((mode) => (
                    <tr key={String(mode.mode)} className="border-t border-white/10">
                      <td className="px-3 py-2">{String(mode.mode)}</td>
                      <td className="px-3 py-2">{String(mode.effective_index)}</td>
                      <td className="px-3 py-2">{String(mode.beta_per_m)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <Plot
              data={[
                {
                  x: plots.effective_index?.x ?? [],
                  y: numericSeries(plots.effective_index?.y),
                  type: "scatter",
                  mode: "lines+markers",
                  name: "Effective index",
                  line: { color: "#38bdf8", width: 3 },
                  marker: { color: "#e2e8f0", size: 7 },
                },
                {
                  x: plots.beta?.x ?? [],
                  y: numericSeries(plots.beta?.y),
                  type: "scatter",
                  mode: "lines",
                  name: "Propagation constant",
                  yaxis: "y2",
                  line: { color: "#f97316", width: 2, dash: "dot" },
                },
              ]}
              layout={{
                autosize: true,
                paper_bgcolor: "rgba(0,0,0,0)",
                plot_bgcolor: "rgba(255,255,255,0.02)",
                font: { color: "#d6ecff" },
                legend: compactPlots ? { orientation: "h", y: -0.2, x: 0, font: { size: 10 } } : { orientation: "h", y: 1.14, x: 0 },
                margin: compactPlots ? { l: 46, r: 52, t: 20, b: 68 } : { l: 50, r: 60, t: 20, b: 45 },
                xaxis: { title: "EM mode index", gridcolor: "rgba(255,255,255,0.12)", automargin: true },
                yaxis: { title: "n_eff", gridcolor: "rgba(255,255,255,0.12)", automargin: true },
                yaxis2: { title: "beta / m", overlaying: "y", side: "right", automargin: true },
              }}
              style={{ width: "100%", height: compactPlots ? "300px" : "340px" }}
              config={{ displaylogo: false, responsive: true }}
            />
          </div>
        </Panel>

        <Panel title="Acoustic Modes" eyebrow="AC Solve">
          <div className="space-y-4">
            <div className="overflow-hidden rounded-2xl border border-white/10">
              <table className="w-full text-sm">
                <thead className="bg-white/6 text-left text-[color:var(--muted)]">
                  <tr>
                    <th className="px-3 py-2">Mode</th>
                    <th className="px-3 py-2">GHz</th>
                    <th className="px-3 py-2">Total</th>
                    <th className="px-3 py-2">PE</th>
                    <th className="px-3 py-2">MB</th>
                  </tr>
                </thead>
                <tbody>
                  {acousticModes.map((mode) => (
                    <tr key={String(mode.mode)} className="border-t border-white/10">
                      <td className="px-3 py-2">{String(mode.mode)}</td>
                      <td className="px-3 py-2">{String(mode.frequency_ghz)}</td>
                      <td className="px-3 py-2">{String(mode.gain_total)}</td>
                      <td className="px-3 py-2">{String(mode.gain_pe)}</td>
                      <td className="px-3 py-2">{String(mode.gain_mb)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <Plot
              data={[
                {
                  x: plots.acoustic_frequency?.x ?? [],
                  y: numericSeries(plots.acoustic_frequency?.y),
                  type: "scatter",
                  mode: "lines+markers",
                  name: "Frequency",
                  line: { color: "#60a5fa", width: 2 },
                  marker: { size: 6 },
                },
                {
                  x: plots.acoustic_gain_components?.x ?? [],
                  y: numericSeries(plots.acoustic_gain_components?.total),
                  type: "bar",
                  name: "Total gain",
                  marker: { color: "#22c55e", opacity: 0.7 },
                  yaxis: "y2",
                },
                {
                  x: plots.acoustic_gain_components?.x ?? [],
                  y: numericSeries(plots.acoustic_gain_components?.photoelastic),
                  type: "bar",
                  name: "PE",
                  marker: { color: "#f97316", opacity: 0.65 },
                  yaxis: "y2",
                },
                {
                  x: plots.acoustic_gain_components?.x ?? [],
                  y: numericSeries(plots.acoustic_gain_components?.moving_boundary),
                  type: "bar",
                  name: "MB",
                  marker: { color: "#a78bfa", opacity: 0.65 },
                  yaxis: "y2",
                },
              ]}
              layout={{
                barmode: "group",
                autosize: true,
                paper_bgcolor: "rgba(0,0,0,0)",
                plot_bgcolor: "rgba(255,255,255,0.02)",
                font: { color: "#d6ecff" },
                legend: compactPlots ? { orientation: "h", y: -0.24, x: 0, font: { size: 10 } } : { orientation: "h", y: 1.18, x: 0 },
                margin: compactPlots ? { l: 48, r: 56, t: 20, b: 74 } : { l: 50, r: 60, t: 20, b: 45 },
                xaxis: { title: "AC mode index", gridcolor: "rgba(255,255,255,0.12)", automargin: true },
                yaxis: { title: "Frequency (GHz)", gridcolor: "rgba(255,255,255,0.12)", automargin: true },
                yaxis2: { title: "Gain (1/Wm)", overlaying: "y", side: "right", automargin: true },
              }}
              style={{ width: "100%", height: compactPlots ? "300px" : "340px" }}
              config={{ displaylogo: false, responsive: true }}
            />
          </div>
        </Panel>
      </div>

      <div className="grid gap-5 xl:grid-cols-2">
        <Panel title="Gain Spectrum" eyebrow="Full Range">
          <SpectrumFigure title="SBS gain spectrum" spectrum={plots.gain_spectra} compact={compactPlots} />
        </Panel>
        <Panel title="Gain Spectrum" eyebrow="Zoom + Log">
          <SpectrumFigure title="Peak-region spectrum" spectrum={plots.gain_spectra_zoom} logY compact={compactPlots} />
        </Panel>
      </div>

      {artifactWarnings.length > 0 ? (
        <Panel title="Artifact Notes" eyebrow="NumBAT Rendering Warnings">
          <div className="space-y-2">
            {artifactWarnings.map((warning) => (
              <div key={warning} className="rounded-2xl border border-amber-500/20 bg-amber-500/10 px-4 py-3 text-sm text-[color:var(--warning-text)]">
                {warning}
              </div>
            ))}
          </div>
        </Panel>
      ) : null}

      <Panel title="NumBAT Figure Gallery" eyebrow="Generated Artifacts">
        <ArtifactGallery artifacts={artifacts} />
      </Panel>
    </div>
  );
}
