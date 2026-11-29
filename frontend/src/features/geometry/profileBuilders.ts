import type { FiberGeometry, FiberLayer, MaterialRecord } from "../../types/api";

export interface FormulaProfileConfig {
  name: string;
  coreRadiusUm: number;
  coreMaterialId: string;
  shellThicknessesCsv: string;
  explicitRadiiCsv: string;
  periodCount: number;
  chirpFactor: number;
  alternatingMaterialA: string;
  alternatingMaterialB: string;
  capMaterialId: string;
}

export interface GeneratorLibraryConfig {
  coreRadiusUm: number;
  innerCladdingRadiusUm: number;
  outerRadiusUm: number;
  shellPairs: number;
  shellHighThicknessUm: number;
  shellLowThicknessUm: number;
  coreMaterialId: string;
  claddingMaterialId: string;
  trenchMaterialId: string;
  coatingMaterialId: string;
  shellHighMaterialId: string;
  shellLowMaterialId: string;
  airMaterialId: string;
}

const palette = [
  "#38bdf8",
  "#818cf8",
  "#22c55e",
  "#f59e0b",
  "#fb7185",
  "#2dd4bf",
  "#f97316",
  "#a78bfa",
  "#14b8a6",
  "#60a5fa",
];

function layerColor(index: number): string {
  return palette[index % palette.length];
}

function clampPositive(value: number, fallback: number): number {
  return Number.isFinite(value) && value > 0 ? value : fallback;
}

function parseCsvNumbers(csv: string): number[] {
  return csv
    .split(/[,\n]+/)
    .map((value) => Number(value.trim()))
    .filter((value) => Number.isFinite(value) && value > 0);
}

export function defaultMaterialId(materials: MaterialRecord[], preferredIds: string[], fallback = "silica_fused"): string {
  for (const id of preferredIds) {
    if (materials.some((material) => material.id === id)) {
      return id;
    }
  }
  return materials[0]?.id ?? fallback;
}

export function appendLayer(geometry: FiberGeometry, materialId: string): FiberGeometry {
  const previousRadius = geometry.layers[geometry.layers.length - 1]?.radius_um ?? 0;
  const index = geometry.layers.length;
  return {
    ...geometry,
    layers: [
      ...geometry.layers,
      {
        id: `layer_${Date.now()}_${index}`,
        name: `Layer ${index + 1}`,
        material_id: materialId,
        radius_um: Number((previousRadius + Math.max(2, previousRadius * 0.18 || 8)).toFixed(4)),
        color: layerColor(index),
        visible: true,
      },
    ],
  };
}

export function insertRingAfter(geometry: FiberGeometry, index: number, materialId: string): FiberGeometry {
  const inner = geometry.layers[index];
  if (!inner) return geometry;
  const next = geometry.layers[index + 1];
  const thickness = next ? Math.max(0.05, Math.min(1, (next.radius_um - inner.radius_um) / 3)) : Math.max(0.5, inner.radius_um * 0.2);
  const ring: FiberLayer = {
    id: `ring_after_${inner.id}`,
    name: "Ring",
    material_id: materialId,
    radius_um: Number((inner.radius_um + thickness).toFixed(4)),
    color: layerColor(index + 1),
    visible: true,
  };
  return { ...geometry, layers: [...geometry.layers.slice(0, index + 1), ring, ...geometry.layers.slice(index + 1)] };
}

export function reorderLayers(geometry: FiberGeometry, fromIndex: number, toIndex: number): FiberGeometry {
  if (toIndex < 0 || toIndex >= geometry.layers.length || fromIndex === toIndex) {
    return geometry;
  }
  const layers = [...geometry.layers];
  const [moved] = layers.splice(fromIndex, 1);
  layers.splice(toIndex, 0, moved);
  const normalized = layers.map((layer, index) => ({
    ...layer,
    radius_um: Number(
      Math.max(
        layer.radius_um,
        index === 0 ? layer.radius_um : layers[index - 1].radius_um + 0.01,
      ).toFixed(4),
    ),
  }));
  return { ...geometry, layers: normalized };
}

export function duplicateLayer(geometry: FiberGeometry, index: number): FiberGeometry {
  const layers = [...geometry.layers];
  const source = layers[index];
  const previousRadius = source.radius_um;
  const nextRadius = layers[index + 1]?.radius_um ?? previousRadius + Math.max(1, previousRadius * 0.08);
  const duplicated: FiberLayer = {
    ...source,
    id: `${source.id}_copy_${Date.now()}`,
    name: `${source.name} Copy`,
    radius_um: Number(((previousRadius + nextRadius) / 2).toFixed(4)),
    color: layerColor(index + 1),
  };
  layers.splice(index + 1, 0, duplicated);
  return { ...geometry, layers };
}

export function removeLayer(geometry: FiberGeometry, index: number): FiberGeometry {
  if (geometry.layers.length <= 1) {
    return geometry;
  }
  return { ...geometry, layers: geometry.layers.filter((_, layerIndex) => layerIndex !== index) };
}

export function generateCoatedTelecomFiber(config: GeneratorLibraryConfig): FiberGeometry {
  return {
    name: "Coated Telecom Fiber",
    type: "concentric_circular_fiber",
    layers: [
      {
        id: "core",
        name: "Core",
        material_id: config.coreMaterialId,
        radius_um: clampPositive(config.coreRadiusUm, 4.1),
        color: layerColor(0),
        visible: true,
      },
      {
        id: "cladding",
        name: "Cladding",
        material_id: config.claddingMaterialId,
        radius_um: clampPositive(config.innerCladdingRadiusUm, 62.5),
        color: layerColor(1),
        visible: true,
      },
      {
        id: "coating",
        name: "Coating",
        material_id: config.coatingMaterialId,
        radius_um: clampPositive(config.outerRadiusUm, 72.5),
        color: layerColor(2),
        visible: true,
      },
    ],
    show_jacket_overlay: true,
  };
}

export function generateWFiber(config: GeneratorLibraryConfig): FiberGeometry {
  return {
    name: "W-Fiber Profile",
    type: "concentric_circular_fiber",
    layers: [
      {
        id: "core",
        name: "Core",
        material_id: config.coreMaterialId,
        radius_um: clampPositive(config.coreRadiusUm, 4.3),
        color: layerColor(0),
        visible: true,
      },
      {
        id: "trench",
        name: "Depressed Trench",
        material_id: config.trenchMaterialId,
        radius_um: clampPositive(config.coreRadiusUm + 4.2, 8.5),
        color: layerColor(1),
        visible: true,
      },
      {
        id: "outer_cladding",
        name: "Outer Cladding",
        material_id: config.claddingMaterialId,
        radius_um: clampPositive(config.outerRadiusUm, 62.5),
        color: layerColor(2),
        visible: true,
      },
    ],
  };
}

export function generateBraggFiber(config: GeneratorLibraryConfig): FiberGeometry {
  const layers: FiberLayer[] = [
    {
      id: "core",
      name: "Core",
      material_id: config.airMaterialId,
      radius_um: clampPositive(config.coreRadiusUm, 6),
      color: layerColor(0),
      visible: true,
    },
  ];
  let radius = layers[0].radius_um;
  const shellPairs = Math.max(1, Math.floor(config.shellPairs));
  for (let pair = 0; pair < shellPairs; pair += 1) {
    radius += clampPositive(config.shellHighThicknessUm, 0.9);
    layers.push({
      id: `high_${pair + 1}`,
      name: `High Shell ${pair + 1}`,
      material_id: config.shellHighMaterialId,
      radius_um: Number(radius.toFixed(4)),
      color: layerColor(pair * 2 + 1),
      visible: true,
    });
    radius += clampPositive(config.shellLowThicknessUm, 1.2);
    layers.push({
      id: `low_${pair + 1}`,
      name: `Low Shell ${pair + 1}`,
      material_id: config.shellLowMaterialId,
      radius_um: Number(radius.toFixed(4)),
      color: layerColor(pair * 2 + 2),
      visible: true,
    });
  }
  return {
    name: "Bragg Radial Stack",
    type: "concentric_circular_fiber",
    layers,
  };
}

export function generateHollowCoreRadial(config: GeneratorLibraryConfig): FiberGeometry {
  const layers: FiberLayer[] = [
    {
      id: "hollow_core",
      name: "Hollow Core",
      material_id: config.airMaterialId,
      radius_um: clampPositive(config.coreRadiusUm, 8),
      color: layerColor(0),
      visible: true,
    },
  ];
  let radius = layers[0].radius_um;
  for (let pair = 0; pair < Math.max(2, Math.floor(config.shellPairs)); pair += 1) {
    radius += clampPositive(config.shellHighThicknessUm * (1 + pair * 0.08), 1.0);
    layers.push({
      id: `support_${pair + 1}`,
      name: `Support Ring ${pair + 1}`,
      material_id: config.shellHighMaterialId,
      radius_um: Number(radius.toFixed(4)),
      color: layerColor(pair * 2 + 1),
      visible: true,
    });
    radius += clampPositive(config.shellLowThicknessUm, 1.4);
    layers.push({
      id: `gap_${pair + 1}`,
      name: `Gap Ring ${pair + 1}`,
      material_id: config.airMaterialId,
      radius_um: Number(radius.toFixed(4)),
      color: "#0f172a",
      visible: true,
    });
  }
  layers.push({
    id: "outer_glass",
    name: "Outer Glass Shell",
    material_id: config.claddingMaterialId,
    radius_um: Number((radius + 8).toFixed(4)),
    color: layerColor(layers.length),
    visible: true,
  });
  return {
    name: "Hollow-Core Radial Stack",
    type: "concentric_circular_fiber",
    layers,
  };
}

export function buildFormulaProfile(config: FormulaProfileConfig): FiberGeometry {
  const layers: FiberLayer[] = [];
  const explicitRadii = parseCsvNumbers(config.explicitRadiiCsv);
  const thicknessSequence = parseCsvNumbers(config.shellThicknessesCsv);

  let radii: number[];
  if (explicitRadii.length > 0) {
    radii = explicitRadii.sort((left, right) => left - right);
  } else {
    let radius = clampPositive(config.coreRadiusUm, 4);
    radii = [radius];
    const periods = Math.max(1, Math.floor(config.periodCount));
    const sequence = thicknessSequence.length > 0 ? thicknessSequence : [1.2, 1.8];
    for (let period = 0; period < periods; period += 1) {
      sequence.forEach((thickness, index) => {
        const chirpMultiplier = 1 + config.chirpFactor * (period + index / Math.max(sequence.length, 1));
        radius += clampPositive(thickness * chirpMultiplier, thickness);
        radii.push(Number(radius.toFixed(4)));
      });
    }
  }

  radii.forEach((radius, index) => {
    let materialId: string;
    let name: string;
    if (index === 0) {
      materialId = config.coreMaterialId;
      name = "Core";
    } else if (index === radii.length - 1 && config.capMaterialId) {
      materialId = config.capMaterialId;
      name = "Cap";
    } else {
      materialId = index % 2 === 1 ? config.alternatingMaterialA : config.alternatingMaterialB;
      name = `Shell ${index}`;
    }
    layers.push({
      id: `formula_${index + 1}`,
      name,
      material_id: materialId,
      radius_um: Number(radius.toFixed(4)),
      color: layerColor(index),
      visible: true,
    });
  });

  return {
    name: config.name || "Formula Radial Stack",
    type: "concentric_circular_fiber",
    layers,
  };
}
