import type { FiberGeometry, MaterialRecord } from "../../types/api";

export function FiberPreview({ geometry, materials }: { geometry: FiberGeometry; materials: MaterialRecord[] }) {
  const outerRadius = geometry.layers[geometry.layers.length - 1]?.radius_um ?? 1;
  const scale = 150 / outerRadius;
  const visibleLayers = geometry.layers.filter((layer) => layer.visible);
  const labeledLayers = visibleLayers.length <= 7 ? visibleLayers : [visibleLayers[0], ...visibleLayers.slice(-5)];

  return (
    <svg viewBox="-180 -180 360 360" className="mx-auto aspect-square w-full max-w-[440px]">
      <defs>
        <radialGradient id="fiberGlow" cx="50%" cy="50%" r="60%">
          <stop offset="0%" stopColor="rgba(255,255,255,0.35)" />
          <stop offset="70%" stopColor="rgba(40,180,255,0.16)" />
          <stop offset="100%" stopColor="rgba(0,0,0,0)" />
        </radialGradient>
      </defs>
      <circle r="170" fill="url(#fiberGlow)" />
      {[...visibleLayers].reverse().map((layer) => {
        const material = materials.find((item) => item.id === layer.material_id);
        return (
          <g key={layer.id}>
            <circle
              r={Math.max(8, layer.radius_um * scale)}
              fill={layer.visible ? layer.color : "transparent"}
              stroke="rgba(255,255,255,0.7)"
              strokeWidth="1.2"
              fillOpacity={layer.visible ? 0.84 : 0.1}
            />
            {labeledLayers.some((candidate) => candidate.id === layer.id) ? (
              <text x={0} y={-layer.radius_um * scale + 14} textAnchor="middle" className="fill-white text-[10px] tracking-[0.12em] uppercase">
                {layer.name} · {material?.name ?? layer.material_id}
              </text>
            ) : null}
          </g>
        );
      })}
      <line x1={-165} y1={160} x2={165} y2={160} stroke="rgba(255,255,255,0.4)" strokeDasharray="6 4" />
      <text x={0} y={152} textAnchor="middle" className="fill-white text-[11px]">
        Outer radius {outerRadius.toFixed(2)} um
      </text>
      <text x={0} y={-158} textAnchor="middle" className="fill-white/70 text-[11px] tracking-[0.24em] uppercase">
        {visibleLayers.length} visible shells
      </text>
    </svg>
  );
}
