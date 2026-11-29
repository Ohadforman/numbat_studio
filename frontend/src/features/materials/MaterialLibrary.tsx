import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import { CopyPlus, Database, Plus, Save, Search, Star } from "lucide-react";

import { EmptyState } from "../../components/common/EmptyState";
import { Panel } from "../../components/common/Panel";
import type { MaterialMatrix, MaterialMetadata, MaterialRecord } from "../../types/api";
import { cls, prettyLabel } from "../../utils/format";

interface Props {
  materials: MaterialRecord[];
  selectedMaterialId?: string;
  compareIds: string[];
  onSelectMaterial: (id: string) => void;
  onToggleCompare: (id: string) => void;
  onDuplicate: (id: string) => void;
  onSaveCustom: (material: Pick<MaterialRecord, "name" | "category" | "tags" | "source" | "notes" | "favorite" | "metadata">) => void;
}

interface MaterialDraft {
  name: string;
  category: string;
  tags: string;
  source: string;
  notes: string;
  favorite: boolean;
  metadata: MaterialMetadata;
}

const SECTION_KEYS = [
  { key: "overview", label: "Overview" },
  { key: "optical", label: "Optical" },
  { key: "mechanical", label: "Mechanical" },
  { key: "crystal", label: "Crystal" },
  { key: "orientations", label: "Orientations" },
  { key: "scalar_properties", label: "Scalar Properties" },
] as const;

const TENSOR_LIBRARY: Array<{ key: string; label: string; rows: string[]; cols: string[] }> = [
  { key: "stiffness_c", label: "Stiffness C", rows: ["1", "2", "3", "4", "5", "6"], cols: ["1", "2", "3", "4", "5", "6"] },
  { key: "photoelastic_p", label: "Photoelastic P", rows: ["1", "2", "3", "4", "5", "6"], cols: ["1", "2", "3", "4", "5", "6"] },
  { key: "viscosity_eta", label: "Viscosity Eta", rows: ["1", "2", "3", "4", "5", "6"], cols: ["1", "2", "3", "4", "5", "6"] },
  { key: "piezo_e", label: "Piezo E", rows: ["x", "y", "z"], cols: ["1", "2", "3", "4", "5", "6"] },
  { key: "piezo_d", label: "Piezo D", rows: ["x", "y", "z"], cols: ["1", "2", "3", "4", "5", "6"] },
  { key: "piezo_epsS", label: "Piezo EpsS", rows: ["x", "y", "z"], cols: ["x", "y", "z"] },
  { key: "piezo_epsT", label: "Piezo EpsT", rows: ["x", "y", "z"], cols: ["x", "y", "z"] },
];

function createMatrix(rows: string[], cols: string[]): MaterialMatrix {
  return { rows, cols, values: rows.map(() => cols.map(() => "")) };
}

function cloneMatrix(matrix?: MaterialMatrix): MaterialMatrix | undefined {
  if (!matrix) return undefined;
  return {
    rows: [...matrix.rows],
    cols: [...matrix.cols],
    values: matrix.values.map((row) => [...row]),
  };
}

function cloneMetadata(metadata?: MaterialMetadata): MaterialMetadata {
  const tensors = Object.entries(metadata?.tensors ?? {}).reduce<Record<string, MaterialMatrix>>((accumulator, [key, matrix]) => {
    const cloned = cloneMatrix(matrix);
    if (cloned) {
      accumulator[key] = cloned;
    }
    return accumulator;
  }, {});

  return {
    overview: { ...(metadata?.overview ?? {}) },
    optical: { ...(metadata?.optical ?? {}) },
    mechanical: { ...(metadata?.mechanical ?? {}) },
    crystal: { ...(metadata?.crystal ?? {}) },
    orientations: { ...(metadata?.orientations ?? {}) },
    scalar_properties: { ...(metadata?.scalar_properties ?? {}) },
    tensors,
    raw_json: { ...(metadata?.raw_json ?? {}) },
  };
}

function createEmptyDraft(anisotropic = false): MaterialDraft {
  const metadata = cloneMetadata({
    overview: { chemical: anisotropic ? "Custom crystal" : "Custom glass", author: "NumBAT Studio" },
    optical: { Re_n: anisotropic ? 2.15 : 1.45, Im_n: 0 },
    mechanical: anisotropic ? {} : { EYoung: 72.0e9, nuPoisson: 0.17, s: 2200 },
    crystal: anisotropic ? { crystal_class: "anisotropic", crystal_sym: "trigonal" } : { crystal_class: "glass", crystal_sym: "isotropic" },
    orientations: {},
    scalar_properties: {},
    tensors: anisotropic
      ? {
          stiffness_c: createMatrix(["1", "2", "3", "4", "5", "6"], ["1", "2", "3", "4", "5", "6"]),
          photoelastic_p: createMatrix(["1", "2", "3", "4", "5", "6"], ["1", "2", "3", "4", "5", "6"]),
        }
      : {},
    raw_json: {},
  });
  return {
    name: anisotropic ? "Custom Anisotropic Material" : "Custom Isotropic Material",
    category: anisotropic ? "crystal" : "glass",
    tags: anisotropic ? "custom, anisotropic" : "custom, isotropic",
    source: "local-custom",
    notes: "",
    favorite: false,
    metadata,
  };
}

function createDraftFromMaterial(material?: MaterialRecord): MaterialDraft {
  if (!material) return createEmptyDraft(false);
  return {
    name: material.name,
    category: material.category,
    tags: material.tags.join(", "),
    source: material.source ?? "",
    notes: material.notes ?? "",
    favorite: material.favorite,
    metadata: cloneMetadata(material.metadata),
  };
}

function formatValue(value: unknown): string {
  if (typeof value === "number") {
    if (Math.abs(value) >= 1000 || (Math.abs(value) > 0 && Math.abs(value) < 0.001)) {
      return value.toExponential(4);
    }
    return Number(value.toFixed(6)).toString();
  }
  if (typeof value === "string" && value.trim()) return value;
  return "—";
}

function toPairs(section: unknown): Array<[string, unknown]> {
  if (!section || typeof section !== "object" || Array.isArray(section)) return [];
  return Object.entries(section as Record<string, unknown>).filter(([, value]) => value !== null && value !== undefined && value !== "");
}

function parseFieldValue(value: string): number | string {
  const trimmed = value.trim();
  if (!trimmed) return "";
  const numeric = Number(trimmed);
  return Number.isNaN(numeric) ? trimmed : numeric;
}

function cleanupValue(value: unknown): unknown {
  if (Array.isArray(value)) {
    const cleaned = value.map(cleanupValue).filter((item) => item !== undefined);
    return cleaned.length > 0 ? cleaned : undefined;
  }
  if (value && typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>)
      .map(([key, nested]) => [key, cleanupValue(nested)] as const)
      .filter(([, nested]) => nested !== undefined);
    return entries.length > 0 ? Object.fromEntries(entries) : undefined;
  }
  if (value === "") return undefined;
  return value;
}

function normalizeDraftMetadata(metadata: MaterialMetadata): MaterialMetadata {
  const normalized = cleanupValue({
    overview: metadata.overview ?? {},
    optical: metadata.optical ?? {},
    mechanical: metadata.mechanical ?? {},
    crystal: metadata.crystal ?? {},
    orientations: metadata.orientations ?? {},
    scalar_properties: metadata.scalar_properties ?? {},
    tensors: metadata.tensors ?? {},
    raw_json: metadata.raw_json ?? {},
  });
  return (normalized as MaterialMetadata | undefined) ?? {};
}

function tensorSummary(material: MaterialRecord): string {
  const tensors = Object.keys(material.metadata.tensors ?? {});
  if (tensors.length === 0) return "scalar";
  return `${tensors.length} tensor${tensors.length > 1 ? "s" : ""}`;
}

function MatrixTable({
  title,
  matrix,
  editable = false,
  onChange,
}: {
  title: string;
  matrix: MaterialMatrix;
  editable?: boolean;
  onChange?: (rowIndex: number, colIndex: number, value: string) => void;
}) {
  return (
    <div className="overflow-hidden rounded-2xl border border-white/10 bg-black/10">
      <div className="border-b border-white/10 px-4 py-3">
        <p className="text-sm font-medium">{title}</p>
        <p className="mt-1 text-xs uppercase tracking-[0.22em] text-[color:var(--muted)]">
          {matrix.rows.length} x {matrix.cols.length}
        </p>
      </div>
      <div className="overflow-auto">
        <table className="min-w-full border-collapse text-sm">
          <thead>
            <tr className="bg-white/5 text-[color:var(--muted)]">
              <th className="border-b border-r border-white/10 px-3 py-2 text-left font-medium"> </th>
              {matrix.cols.map((col) => (
                <th key={col} className="border-b border-white/10 px-3 py-2 text-left font-medium">
                  {col}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {matrix.rows.map((row, rowIndex) => (
              <tr key={row}>
                <td className="border-r border-white/10 px-3 py-2 text-[color:var(--muted)]">{row}</td>
                {matrix.cols.map((col, colIndex) => (
                  <td key={`${row}-${col}`} className="border-t border-white/10 px-2 py-2">
                    {editable ? (
                      <input
                        value={String(matrix.values[rowIndex]?.[colIndex] ?? "")}
                        onChange={(event) => onChange?.(rowIndex, colIndex, event.target.value)}
                        className="field min-w-[88px] px-2 py-1 text-xs"
                      />
                    ) : (
                      <span className="font-mono text-[color:var(--accent-text)]">{formatValue(matrix.values[rowIndex]?.[colIndex])}</span>
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function MetadataGrid({
  title,
  section,
  accent,
}: {
  title: string;
  section: Record<string, unknown>;
  accent?: string;
}) {
  const pairs = toPairs(section);
  if (pairs.length === 0) return null;

  return (
    <div className="rounded-[22px] border border-white/10 bg-white/5 p-4">
      <p className="mb-3 text-xs uppercase tracking-[0.22em] text-[color:var(--muted)]">{title}</p>
      <div className="grid gap-3 md:grid-cols-2">
        {pairs.map(([key, value]) => (
          <div key={key} className={cls("rounded-2xl border border-white/10 px-3 py-3", accent ?? "bg-black/10")}>
            <p className="text-[11px] uppercase tracking-[0.18em] text-[color:var(--muted)]">{prettyLabel(key)}</p>
            <p className="mt-2 break-words font-mono text-sm">{formatValue(value)}</p>
          </div>
        ))}
      </div>
    </div>
  );
}

function CompareMetric({ label, value }: { label: string; value: unknown }) {
  return (
    <div className="rounded-2xl border border-white/10 bg-black/10 px-3 py-3">
      <p className="text-[11px] uppercase tracking-[0.18em] text-[color:var(--muted)]">{label}</p>
      <p className="mt-2 font-mono text-sm">{formatValue(value)}</p>
    </div>
  );
}

export function MaterialLibrary({ materials, selectedMaterialId, compareIds, onSelectMaterial, onToggleCompare, onDuplicate, onSaveCustom }: Props) {
  const [query, setQuery] = useState("");
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const deferredQuery = useDeferredValue(query);
  const selected = materials.find((material) => material.id === selectedMaterialId) ?? materials[0];
  const [draft, setDraft] = useState<MaterialDraft>(() => createDraftFromMaterial(selected));

  useEffect(() => {
    setDraft(createDraftFromMaterial(selected));
  }, [selected]);

  const categories = useMemo(() => {
    const values = Array.from(new Set(materials.map((material) => material.category).filter(Boolean))).sort((a, b) => a.localeCompare(b));
    return ["all", ...values];
  }, [materials]);

  const stats = useMemo(
    () => ({
      total: materials.length,
      official: materials.filter((material) => !material.custom).length,
      custom: materials.filter((material) => material.custom).length,
      favorites: materials.filter((material) => material.favorite).length,
    }),
    [materials],
  );

  const filtered = useMemo(() => {
    const value = deferredQuery.trim().toLowerCase();
    return materials.filter((material) => {
      const matchesCategory = categoryFilter === "all" || material.category === categoryFilter;
      const haystack = [
        material.name,
        material.id,
        material.category,
        material.tags.join(" "),
        JSON.stringify(material.metadata.raw_json ?? material.metadata),
      ]
        .join(" ")
        .toLowerCase();
      const matchesQuery = !value || haystack.includes(value);
      return matchesCategory && matchesQuery;
    });
  }, [categoryFilter, deferredQuery, materials]);

  const compareMaterials = compareIds.map((id) => materials.find((item) => item.id === id)).filter(Boolean) as MaterialRecord[];

  const updateDraftSection = (sectionKey: keyof MaterialMetadata, field: string, value: string) => {
    setDraft((current) => ({
      ...current,
      metadata: {
        ...current.metadata,
        [sectionKey]: {
          ...((current.metadata[sectionKey] as Record<string, unknown> | undefined) ?? {}),
          [field]: parseFieldValue(value),
        },
      },
    }));
  };

  const updateMatrixCell = (tensorKey: string, rowIndex: number, colIndex: number, value: string) => {
    setDraft((current) => {
      const existing = current.metadata.tensors?.[tensorKey];
      if (!existing) return current;
      const values = existing.values.map((row) => [...row]);
      values[rowIndex][colIndex] = parseFieldValue(value);
      return {
        ...current,
        metadata: {
          ...current.metadata,
          tensors: {
            ...(current.metadata.tensors ?? {}),
            [tensorKey]: {
              ...existing,
              values,
            },
          },
        },
      };
    });
  };

  const saveDraft = () => {
    onSaveCustom({
      name: draft.name,
      category: draft.category,
      tags: draft.tags
        .split(",")
        .map((tag) => tag.trim())
        .filter(Boolean),
      source: draft.source,
      notes: draft.notes,
      favorite: draft.favorite,
      metadata: normalizeDraftMetadata(draft.metadata),
    });
  };

  return (
    <div className="grid gap-5 xl:grid-cols-[1.08fr_0.92fr]">
      <Panel title="Materials Library" eyebrow="Official NumBAT + Custom" className="min-h-[78vh]">
        <div className="grid gap-3 md:grid-cols-4">
          <div className="rounded-[22px] border border-white/10 bg-white/5 px-4 py-4">
            <p className="text-[11px] uppercase tracking-[0.22em] text-[color:var(--muted)]">Total</p>
            <p className="mt-2 text-2xl font-semibold">{stats.total}</p>
          </div>
          <div className="rounded-[22px] border border-white/10 bg-white/5 px-4 py-4">
            <p className="text-[11px] uppercase tracking-[0.22em] text-[color:var(--muted)]">Official</p>
            <p className="mt-2 text-2xl font-semibold">{stats.official}</p>
          </div>
          <div className="rounded-[22px] border border-white/10 bg-white/5 px-4 py-4">
            <p className="text-[11px] uppercase tracking-[0.22em] text-[color:var(--muted)]">Custom</p>
            <p className="mt-2 text-2xl font-semibold">{stats.custom}</p>
          </div>
          <div className="rounded-[22px] border border-white/10 bg-white/5 px-4 py-4">
            <p className="text-[11px] uppercase tracking-[0.22em] text-[color:var(--muted)]">Favorites</p>
            <p className="mt-2 text-2xl font-semibold">{stats.favorites}</p>
          </div>
        </div>

        <div className="mt-4 flex items-center gap-3 rounded-2xl border border-white/10 bg-white/5 px-3 py-3">
          <Search size={16} className="text-[color:var(--muted)]" />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search by material, tensor, optical property, chemical, or note"
            className="w-full bg-transparent text-sm outline-none placeholder:text-[color:var(--muted)]"
          />
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {categories.map((category) => (
            <button
              key={category}
              onClick={() => setCategoryFilter(category)}
              className={cls(
                "rounded-full px-3 py-1.5 text-xs uppercase tracking-[0.18em] transition",
                categoryFilter === category ? "bg-accent-500 text-slate-950" : "bg-white/8 text-[color:var(--muted)] hover:bg-white/14",
              )}
            >
              {category === "all" ? "All categories" : category}
            </button>
          ))}
        </div>

        <div className="mt-4 flex items-center justify-between text-sm text-[color:var(--muted)]">
          <span>{filtered.length} materials visible</span>
          <span>Selected for compare: {compareIds.length}/3</span>
        </div>

        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {filtered.map((material, index) => (
            <motion.button
              key={material.id}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: index * 0.02 }}
              onClick={() => onSelectMaterial(material.id)}
              className={cls(
                "rounded-[22px] border p-4 text-left transition",
                selected?.id === material.id ? "border-accent-300 bg-accent-500/10 shadow-glow" : "border-white/10 bg-white/5 hover:border-white/20 hover:bg-white/8",
              )}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="font-medium">{material.name}</p>
                  <p className="mt-1 text-xs uppercase tracking-[0.22em] text-[color:var(--muted)]">{material.category}</p>
                </div>
                {material.favorite ? <Star size={16} className="fill-amber-300 text-amber-300" /> : null}
              </div>

              <div className="mt-4 grid gap-2 sm:grid-cols-3">
                <div className="rounded-2xl border border-white/10 bg-black/10 px-3 py-2">
                  <p className="text-[10px] uppercase tracking-[0.18em] text-[color:var(--muted)]">Kind</p>
                  <p className="mt-1 text-sm">{material.custom ? "Custom" : "Official"}</p>
                </div>
                <div className="rounded-2xl border border-white/10 bg-black/10 px-3 py-2">
                  <p className="text-[10px] uppercase tracking-[0.18em] text-[color:var(--muted)]">Index</p>
                  <p className="mt-1 font-mono text-sm">{formatValue(material.metadata.optical?.Re_n)}</p>
                </div>
                <div className="rounded-2xl border border-white/10 bg-black/10 px-3 py-2">
                  <p className="text-[10px] uppercase tracking-[0.18em] text-[color:var(--muted)]">Model</p>
                  <p className="mt-1 text-sm">{tensorSummary(material)}</p>
                </div>
              </div>

              <div className="mt-4 flex flex-wrap gap-2">
                {material.tags.slice(0, 5).map((tag) => (
                  <span key={tag} className="rounded-full bg-white/8 px-2 py-1 text-[11px] text-[color:var(--muted)]">
                    {tag}
                  </span>
                ))}
              </div>

              <div className="mt-4 flex flex-wrap gap-2 text-xs">
                <button
                  onClick={(event) => {
                    event.stopPropagation();
                    onToggleCompare(material.id);
                  }}
                  className="rounded-full bg-white/8 px-3 py-1.5 hover:bg-white/14"
                >
                  {compareIds.includes(material.id) ? "Selected" : "Compare"}
                </button>
                <button
                  onClick={(event) => {
                    event.stopPropagation();
                    onDuplicate(material.id);
                  }}
                  className="inline-flex items-center gap-1 rounded-full bg-white/8 px-3 py-1.5 hover:bg-white/14"
                >
                  <CopyPlus size={14} />
                  Duplicate
                </button>
              </div>
            </motion.button>
          ))}
        </div>
      </Panel>

      <div className="space-y-5">
        <Panel
          title={selected?.name ?? "Select a material"}
          eyebrow="Full Material Data"
          aside={
            selected ? (
              <div className="rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-xs uppercase tracking-[0.18em] text-[color:var(--muted)]">
                {selected.custom ? "Custom" : "Official"} Material
              </div>
            ) : null
          }
        >
          {selected ? (
            <div className="space-y-4">
              <div className="grid gap-3 md:grid-cols-3">
                <CompareMetric label="Material ID" value={selected.id} />
                <CompareMetric label="Source" value={selected.source} />
                <CompareMetric label="Tensor Groups" value={Object.keys(selected.metadata.tensors ?? {}).length} />
              </div>

              <p className="text-sm text-[color:var(--muted)]">{selected.notes || "No notes were provided for this material."}</p>

              {SECTION_KEYS.map(({ key, label }) => (
                <MetadataGrid key={key} title={label} section={(selected.metadata[key] as Record<string, unknown> | undefined) ?? {}} />
              ))}

              {Object.entries(selected.metadata.tensors ?? {}).length > 0 ? (
                <div className="space-y-3 rounded-[22px] border border-white/10 bg-white/5 p-4">
                  <p className="text-xs uppercase tracking-[0.22em] text-[color:var(--muted)]">Tensor Matrices</p>
                  {Object.entries(selected.metadata.tensors ?? {}).map(([key, matrix]) => (
                    <MatrixTable key={key} title={prettyLabel(key)} matrix={matrix} />
                  ))}
                </div>
              ) : null}

              <details className="rounded-[22px] border border-white/10 bg-white/5 p-4">
                <summary className="cursor-pointer list-none text-xs uppercase tracking-[0.22em] text-[color:var(--muted)]">
                  Raw NumBAT JSON
                </summary>
                <pre className="mt-4 overflow-auto whitespace-pre-wrap break-words rounded-2xl bg-black/20 p-4 font-mono text-sm text-cyan-100/90">
                  {JSON.stringify(selected.metadata.raw_json ?? selected.metadata, null, 2)}
                </pre>
              </details>
            </div>
          ) : (
            <EmptyState title="No material selected" body="Pick a material card to inspect the full grouped metadata, tensor matrices, and raw NumBAT JSON." />
          )}
        </Panel>

        <Panel
          title="Custom Material Editor"
          eyebrow="Matrix-Aware Builder"
          aside={
            <div className="flex flex-wrap gap-2">
              <button
                onClick={() => setDraft(createEmptyDraft(false))}
                className="inline-flex items-center gap-2 rounded-full bg-white/8 px-3 py-2 text-xs uppercase tracking-[0.16em] hover:bg-white/14"
              >
                <Plus size={14} />
                Isotropic
              </button>
              <button
                onClick={() => setDraft(createEmptyDraft(true))}
                className="inline-flex items-center gap-2 rounded-full bg-white/8 px-3 py-2 text-xs uppercase tracking-[0.16em] hover:bg-white/14"
              >
                <Database size={14} />
                Anisotropic
              </button>
              <button onClick={saveDraft} className="rounded-full bg-accent-500 px-4 py-2 text-sm font-medium text-slate-950 hover:bg-accent-300">
                <Save size={15} className="mr-2 inline" />
                Save custom
              </button>
            </div>
          }
        >
          <div className="space-y-4">
            <div className="grid gap-3 md:grid-cols-2">
              <input value={draft.name} onChange={(event) => setDraft({ ...draft, name: event.target.value })} className="field" placeholder="Material name" />
              <input value={draft.category} onChange={(event) => setDraft({ ...draft, category: event.target.value })} className="field" placeholder="Category" />
            </div>
            <div className="grid gap-3 md:grid-cols-2">
              <input value={draft.tags} onChange={(event) => setDraft({ ...draft, tags: event.target.value })} className="field" placeholder="tag1, tag2" />
              <input value={draft.source} onChange={(event) => setDraft({ ...draft, source: event.target.value })} className="field" placeholder="Source" />
            </div>
            <textarea value={draft.notes} onChange={(event) => setDraft({ ...draft, notes: event.target.value })} className="field min-h-[90px]" placeholder="Notes" />

            <div className="grid gap-4 xl:grid-cols-2">
              <div className="space-y-4">
                <div className="rounded-[22px] border border-white/10 bg-white/5 p-4">
                  <p className="mb-3 text-xs uppercase tracking-[0.22em] text-[color:var(--muted)]">Overview</p>
                  <div className="grid gap-3 md:grid-cols-2">
                    {["chemical", "author", "institution", "date", "format"].map((field) => (
                      <input
                        key={field}
                        value={String(draft.metadata.overview?.[field] ?? "")}
                        onChange={(event) => updateDraftSection("overview", field, event.target.value)}
                        className="field"
                        placeholder={prettyLabel(field)}
                      />
                    ))}
                  </div>
                </div>

                <div className="rounded-[22px] border border-white/10 bg-white/5 p-4">
                  <p className="mb-3 text-xs uppercase tracking-[0.22em] text-[color:var(--muted)]">Optical</p>
                  <div className="grid gap-3 md:grid-cols-2">
                    {["Re_n", "Im_n", "eps_xx_r", "eps_yy_r", "eps_zz_r"].map((field) => (
                      <input
                        key={field}
                        value={String(draft.metadata.optical?.[field] ?? "")}
                        onChange={(event) => updateDraftSection("optical", field, event.target.value)}
                        className="field"
                        placeholder={field}
                      />
                    ))}
                  </div>
                </div>

                <div className="rounded-[22px] border border-white/10 bg-white/5 p-4">
                  <p className="mb-3 text-xs uppercase tracking-[0.22em] text-[color:var(--muted)]">Mechanical</p>
                  <div className="grid gap-3 md:grid-cols-2">
                    {["s", "EYoung", "nuPoisson", "c_11", "c_12", "c_44"].map((field) => (
                      <input
                        key={field}
                        value={String(draft.metadata.mechanical?.[field] ?? "")}
                        onChange={(event) => updateDraftSection("mechanical", field, event.target.value)}
                        className="field"
                        placeholder={field}
                      />
                    ))}
                  </div>
                </div>
              </div>

              <div className="space-y-4">
                <div className="rounded-[22px] border border-white/10 bg-white/5 p-4">
                  <p className="mb-3 text-xs uppercase tracking-[0.22em] text-[color:var(--muted)]">Crystal + Orientation</p>
                  <div className="grid gap-3 md:grid-cols-2">
                    {["crystal_class", "crystal_sym"].map((field) => (
                      <input
                        key={field}
                        value={String(draft.metadata.crystal?.[field] ?? "")}
                        onChange={(event) => updateDraftSection("crystal", field, event.target.value)}
                        className="field"
                        placeholder={field}
                      />
                    ))}
                    {["orientation_theta", "orientation_phi", "orientation_alpha", "orientation_beta"].map((field) => (
                      <input
                        key={field}
                        value={String(draft.metadata.orientations?.[field] ?? "")}
                        onChange={(event) => updateDraftSection("orientations", field, event.target.value)}
                        className="field"
                        placeholder={field}
                      />
                    ))}
                  </div>
                </div>

                <div className="rounded-[22px] border border-white/10 bg-white/5 p-4">
                  <p className="mb-3 text-xs uppercase tracking-[0.22em] text-[color:var(--muted)]">Scalar Properties</p>
                  <div className="grid gap-3 md:grid-cols-2">
                    {["eps_xx", "eps_yy", "eps_zz", "eps_xy", "eps_xz", "eps_yz"].map((field) => (
                      <input
                        key={field}
                        value={String(draft.metadata.scalar_properties?.[field] ?? "")}
                        onChange={(event) => updateDraftSection("scalar_properties", field, event.target.value)}
                        className="field"
                        placeholder={field}
                      />
                    ))}
                  </div>
                </div>

                <div className="rounded-[22px] border border-white/10 bg-white/5 p-4">
                  <p className="mb-3 text-xs uppercase tracking-[0.22em] text-[color:var(--muted)]">Tensor Templates</p>
                  <div className="flex flex-wrap gap-2">
                    {TENSOR_LIBRARY.map((tensor) => {
                      const exists = Boolean(draft.metadata.tensors?.[tensor.key]);
                      return (
                        <button
                          key={tensor.key}
                          onClick={() =>
                            setDraft((current) => ({
                              ...current,
                              metadata: {
                                ...current.metadata,
                                tensors: {
                                  ...(current.metadata.tensors ?? {}),
                                  ...(exists ? {} : { [tensor.key]: createMatrix(tensor.rows, tensor.cols) }),
                                },
                              },
                            }))
                          }
                          className={cls(
                            "rounded-full px-3 py-1.5 text-xs uppercase tracking-[0.16em] transition",
                            exists ? "bg-emerald-400/15 text-emerald-200" : "bg-white/8 text-[color:var(--muted)] hover:bg-white/14",
                          )}
                        >
                          {exists ? `${tensor.label} loaded` : `Add ${tensor.label}`}
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>
            </div>

            {Object.entries(draft.metadata.tensors ?? {}).length > 0 ? (
              <div className="space-y-3 rounded-[22px] border border-white/10 bg-white/5 p-4">
                <p className="text-xs uppercase tracking-[0.22em] text-[color:var(--muted)]">Editable Matrices</p>
                {Object.entries(draft.metadata.tensors ?? {}).map(([key, matrix]) => (
                  <MatrixTable key={key} title={prettyLabel(key)} matrix={matrix} editable onChange={(rowIndex, colIndex, value) => updateMatrixCell(key, rowIndex, colIndex, value)} />
                ))}
              </div>
            ) : null}

            <details className="rounded-[22px] border border-white/10 bg-white/5 p-4">
              <summary className="cursor-pointer list-none text-xs uppercase tracking-[0.22em] text-[color:var(--muted)]">
                Save Preview
              </summary>
              <pre className="mt-4 overflow-auto whitespace-pre-wrap break-words rounded-2xl bg-black/20 p-4 font-mono text-sm text-cyan-100/90">
                {JSON.stringify(
                  {
                    name: draft.name,
                    category: draft.category,
                    tags: draft.tags.split(",").map((tag) => tag.trim()).filter(Boolean),
                    source: draft.source,
                    notes: draft.notes,
                    favorite: draft.favorite,
                    metadata: normalizeDraftMetadata(draft.metadata),
                  },
                  null,
                  2,
                )}
              </pre>
            </details>
          </div>
        </Panel>

        <Panel title="Compare Tray" eyebrow="Side-by-side">
          {compareMaterials.length > 0 ? (
            <div className="space-y-3">
              {compareMaterials.map((material) => (
                <div key={material.id} className="rounded-[22px] border border-white/10 bg-white/5 p-4">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="font-medium">{material.name}</p>
                      <p className="mt-1 text-xs uppercase tracking-[0.18em] text-[color:var(--muted)]">{material.category}</p>
                    </div>
                    <button onClick={() => onToggleCompare(material.id)} className="rounded-full bg-white/8 px-3 py-1 text-xs hover:bg-white/14">
                      Remove
                    </button>
                  </div>
                  <div className="mt-4 grid gap-3 md:grid-cols-3">
                    <CompareMetric label="Re n" value={material.metadata.optical?.Re_n} />
                    <CompareMetric label="Density" value={material.metadata.mechanical?.s ?? material.metadata.scalar_properties?.s} />
                    <CompareMetric label="Tensor groups" value={Object.keys(material.metadata.tensors ?? {}).length} />
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <EmptyState title="Compare materials" body="Use the compare action on material cards to build a short list for side-by-side inspection." />
          )}
        </Panel>
      </div>
    </div>
  );
}
