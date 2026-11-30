"""Import a measured refractive-index profile and turn it into a NumBAT geometry.

Pipeline
--------
1. parse      analyser export (e.g. "Radius (mm),Refractive Index") or any 2-column r,n text
2. crop       drop the immersion-oil region outside the preform/fibre edge
3. centre     find the axis from the two edges and fold both sides (average)
4. reference  delta-n relative to the cladding (median of the outer region)
5. scale      preform radius -> fibre radius (draw ratio)
6. staircase  optimal piecewise-constant fit with <= 15 rings (NumBAT onion limit)
7. materials  each ring becomes a NumBAT material: GeO2 (dn>0) or F (dn<0) in
              silica, with index and longitudinal velocity from
              Jen, Safaai-Jazi & Farnell, IEEE TUFFC 33, 634 (1986):
                  GeO2: dn/n = +0.056 %/wt%, dV_L/V_L = -0.47 %/wt%
                  F   : dn/n = -0.31  %/wt%, dV_L/V_L = -3.6  %/wt%
              Shear velocity is scaled by the same fraction (constant Poisson
              ratio) and density is kept at the silica value -- both are
              stated assumptions. ``velocity_scale`` lets a measured Brillouin
              frequency calibrate the acoustics.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any

import numpy as np

from app.numbat_adapter.adapter import STUDIO_MATERIALS_DIR, install_studio_materials
from app.schemas.geometry import FiberGeometry

PROFILE_MATERIALS_DIR = STUDIO_MATERIALS_DIR / "profiles"
MAX_RINGS = 15  # NumBAT onion template supports layers a..o

SILICA = {"n": 1.444, "rho": 2200.0, "c11": 78e9, "c12": 16e9, "c44": 31e9, "p11": 0.121, "p12": 0.270, "p44": -0.0745}
DOPANTS = {
    "GeO2": {"dn_rel_per_wt": 0.056e-2, "dvl_rel_per_wt": -0.47e-2},
    "F": {"dn_rel_per_wt": -0.31e-2, "dvl_rel_per_wt": -3.6e-2},
    "Al2O3": {"dn_rel_per_wt": 0.063e-2, "dvl_rel_per_wt": 0.42e-2},
    "P2O5": {"dn_rel_per_wt": 0.020e-2, "dvl_rel_per_wt": -0.31e-2},
}
PALETTE = ["#f97316", "#facc15", "#38bdf8", "#818cf8", "#22c55e", "#2dd4bf", "#fb7185", "#a78bfa", "#60a5fa", "#f472b6", "#34d399", "#fbbf24", "#93c5fd", "#c4b5fd", "#6058ff"]


# ----------------------------------------------------------------- parsing
def parse_profile_text(text: str) -> dict[str, Any]:
    """Return {"r": array, "n": array, "units": "mm"|"um", "meta": {...}}."""
    meta: dict[str, Any] = {}
    rows: list[tuple[float, float]] = []
    units = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = [p.strip() for p in re.split(r"[,\t; ]+", line) if p.strip()]
        try:
            r_val, n_val = float(parts[0]), float(parts[1])
            rows.append((r_val, n_val))
            continue
        except (ValueError, IndexError):
            pass
        lowered = line.lower()
        if "radius" in lowered:
            units = "um" if ("um" in lowered or "µm" in lowered or "micron" in lowered) else "mm" if "mm" in lowered else units
        cells = [c.strip() for c in line.split(",")]
        for key, value in zip(cells[::2], cells[1::2]):
            if key and value:
                meta[key] = value
    if len(rows) < 20:
        raise ValueError("Could not find at least 20 numeric (radius, index) rows in the file.")
    data = np.array(rows, dtype=float)
    order = np.argsort(data[:, 0])
    return {"r": data[order, 0], "n": data[order, 1], "units": units or "mm", "meta": meta}


# --------------------------------------------------------------- analysis
def _find_edges(r: np.ndarray, n: np.ndarray) -> tuple[float, float]:
    """Outermost large step on each side = preform/fibre edge (oil boundary)."""
    span = float(np.ptp(n))
    step = max(int(len(r) * 0.004), 2)
    jumps = np.abs(n[2 * step:] - n[:-2 * step])
    centers = r[step:-step]
    threshold = 0.2 * span
    left = centers[(centers < 0) & (jumps > threshold)] if np.any(r < 0) else np.array([])
    right = centers[(centers > 0) & (jumps > threshold)]
    left_edge = float(left.min()) if len(left) else float(r.min())
    right_edge = float(right.max()) if len(right) else float(r.max())
    # Only treat a step as an edge if the region beyond it is flat (oil plateau).
    def flat_outside(edge: float, side: int) -> bool:
        mask = (r > edge + 3 * (r[1] - r[0])) if side > 0 else (r < edge - 3 * (r[1] - r[0]))
        return mask.sum() > 10 and float(np.std(n[mask])) < 0.05 * span
    if not flat_outside(right_edge, +1):
        right_edge = float(r.max())
    if not flat_outside(left_edge, -1):
        left_edge = float(r.min())
    return left_edge, right_edge


def fold_profile(r: np.ndarray, n: np.ndarray, *, edge_radius: float | None = None, center: float | None = None, samples: int = 600) -> dict[str, Any]:
    left, right = _find_edges(r, n)
    has_both_sides = r.min() < 0 < r.max()
    if center is None:
        center = 0.5 * (left + right) if has_both_sides and left > r.min() and right < r.max() else 0.0
    if edge_radius is None:
        edge_radius = 0.5 * (right - left) if has_both_sides else right
    edge_radius = float(edge_radius) * 0.995  # stay inside the transition
    grid = np.linspace(0.0, edge_radius, samples)
    pos = np.interp(grid, r - center, n, left=np.nan, right=np.nan)
    neg = np.interp(-grid, r - center, n, left=np.nan, right=np.nan) if has_both_sides else pos
    folded = np.nanmean(np.vstack([pos, neg]), axis=0)
    asymmetry = float(np.nanmax(np.abs(pos - neg))) if has_both_sides else 0.0
    return {"r": grid, "n": folded, "center": float(center), "edge_radius": float(edge_radius), "asymmetry": asymmetry}


def cladding_reference(r: np.ndarray, n: np.ndarray, inner_fraction: float = 0.55, outer_fraction: float = 0.95) -> float:
    rmax = r.max()
    mask = (r >= inner_fraction * rmax) & (r <= outer_fraction * rmax)
    return float(np.median(n[mask]))


def staircase(r: np.ndarray, y: np.ndarray, rings: int) -> list[tuple[float, float, float]]:
    """Optimal piecewise-constant fit (least squares, dynamic programming).

    Returns [(r_inner, r_outer, value), ...]. Error is weighted by r (area
    weighting) plus a floor so the core still matters.
    """
    m = len(r)
    w = r / r.max() + 0.3  # area weighting, with a floor so the core still counts
    cw = np.concatenate([[0], np.cumsum(w)])
    cwy = np.concatenate([[0], np.cumsum(w * y)])
    cwy2 = np.concatenate([[0], np.cumsum(w * y * y)])

    def cost(i: int, j: int) -> float:  # segment [i, j)
        sw = cw[j] - cw[i]
        mean = (cwy[j] - cwy[i]) / sw
        return float(cwy2[j] - cwy2[i] - sw * mean * mean)

    rings = max(1, min(rings, m))
    inf = float("inf")
    best = np.full((rings + 1, m + 1), inf)
    back = np.zeros((rings + 1, m + 1), dtype=int)
    best[0, 0] = 0.0
    min_len = 2
    for k in range(1, rings + 1):
        for j in range(k * min_len, m + 1):
            candidates = [(best[k - 1, i] + cost(i, j), i) for i in range((k - 1) * min_len, j - min_len + 1) if best[k - 1, i] < inf]
            if candidates:
                best[k, j], back[k, j] = min(candidates)
    segments = []
    j, k = m, rings
    while k > 0:
        i = back[k, j]
        mean = (cwy[j] - cwy[i]) / (cw[j] - cw[i])
        segments.append((i, j, mean))
        j, k = i, k - 1
    segments.reverse()
    edges = np.concatenate([[0.0], 0.5 * (r[1:] + r[:-1]), [r[-1]]])
    return [(float(edges[i]), float(edges[j]), float(v)) for i, j, v in segments]


# --------------------------------------------------------------- materials
def ring_material(name: str, delta_n: float, *, cladding_index: float, velocity_scale: float) -> dict[str, Any]:
    n_total = cladding_index + delta_n
    dn_rel = n_total / SILICA["n"] - 1.0
    if dn_rel >= 0:
        dopant = "GeO2"
    else:
        dopant = "F"
    wt = dn_rel / DOPANTS[dopant]["dn_rel_per_wt"]
    v_factor = (1.0 + DOPANTS[dopant]["dvl_rel_per_wt"] * wt) * velocity_scale
    rho = SILICA["rho"]
    c11 = SILICA["c11"] * v_factor**2
    c44 = SILICA["c44"] * v_factor**2
    return {
        "material_name": name,
        "format": "NumBATMaterial-fmt-2.0",
        "chemical": f"SiO2:{dopant} ({wt:.2f} wt%)",
        "author": "NumBAT Studio profile import",
        "date": "generated",
        "institution": "Local workspace",
        "doi": "10.1109/T-UFFC.1986.26878 (doping coefficients)",
        "comment": (
            f"Ring from a measured index profile: delta-n {delta_n:+.6f} vs cladding. Modelled as {wt:.2f} wt% {dopant} in silica "
            f"(Jen et al. 1986); V_L scaled x{v_factor:.4f}, shear scaled equally, density unchanged."
        ),
        "Re_n": round(n_total, 6),
        "Im_n": 0.0,
        "s": rho,
        "crystal_class": "Isotropic",
        "crystal_sym": "no sym",
        "c_11": round(c11, -6),
        "c_12": round(c11 - 2 * c44, -6),
        "c_44": round(c44, -6),
        "p_11": SILICA["p11"],
        "p_12": SILICA["p12"],
        "p_44": SILICA["p44"],
        "eta_11": 0.0,
        "eta_12": 0.0,
        "eta_44": 0.0,
        "_dopant": dopant,
        "_wt_percent": wt,
        "_v_longitudinal": math.sqrt(c11 / rho),
    }


def _slug(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_")[:40] or "profile"


# ------------------------------------------------------------------ public
def build_from_profile(
    text: str,
    *,
    name: str = "Measured profile",
    fiber_diameter_um: float = 125.0,
    rings: int = 12,
    cladding_index: float = 1.444,
    velocity_scale: float = 1.0,
    preform_radius: float | None = None,
    write_materials: bool = True,
) -> dict[str, Any]:
    parsed = parse_profile_text(text)
    folded = fold_profile(parsed["r"], parsed["n"], edge_radius=preform_radius)
    r_src, n_src = folded["r"], folded["n"]
    absolute = float(np.nanmedian(n_src)) > 1.0
    clad_ref = cladding_reference(r_src, n_src)
    delta = n_src - clad_ref
    scale = (fiber_diameter_um / 2.0) / folded["edge_radius"]
    r_um = r_src * scale

    rings = int(max(2, min(rings, MAX_RINGS)))
    # Fit rings only where the profile has structure: out to the last point
    # with |dn| above 10 % of the largest excursion, plus a 15 % margin.
    # Beyond that is uniform cladding (one ring) -- this keeps rings from
    # being spent on noise or on the oil/edge transition.
    excursion = float(np.max(np.abs(delta)))
    significant = np.nonzero(np.abs(delta) > 0.1 * excursion)[0]
    inner_edge = significant[significant < int(0.9 * len(r_um))]
    feature_radius = float(r_um[inner_edge.max()]) * 1.15 if len(inner_edge) else float(r_um[-1]) * 0.5
    feature_radius = min(feature_radius, 0.85 * float(r_um[-1]))
    inside = r_um <= feature_radius
    steps = staircase(r_um[inside], delta[inside], rings - 1)
    steps.append((steps[-1][1], float(r_um[-1]), 0.0))
    # The last ring is the cladding: snap to exactly 0 so the outer material is
    # the reference glass and merge rings whose dn is ~identical.
    merged: list[list[float]] = []
    for lo, hi, v in steps:
        if merged and abs(merged[-1][2] - v) < 2e-5:
            merged[-1][1] = hi
            merged[-1][2] = (merged[-1][2] + v) / 2
        else:
            merged.append([lo, hi, v])
    merged[-1][2] = 0.0
    merged[-1][1] = fiber_diameter_um / 2.0

    slug = f'{_slug(parsed["meta"].get("Preform ID", name))}_{rings}r' 
    materials = []
    layers = []
    for index, (lo, hi, v) in enumerate(merged):
        material_name = f"prof_{slug}_L{index:02d}"
        material = ring_material(material_name, v, cladding_index=cladding_index, velocity_scale=velocity_scale)
        materials.append(material)
        layers.append(
            {
                "id": f"ring{index:02d}" if index < len(merged) - 1 else "cladding",
                "name": "Core" if index == 0 else ("Cladding" if index == len(merged) - 1 else f"Ring {index}"),
                "material_id": material_name,
                "radius_um": round(hi, 4),
                "color": PALETTE[index % len(PALETTE)],
                "visible": True,
            }
        )
    geometry = FiberGeometry(name=name, layers=layers)

    if write_materials:
        PROFILE_MATERIALS_DIR.mkdir(parents=True, exist_ok=True)
        for old in PROFILE_MATERIALS_DIR.glob(f"prof_{slug}_L*.json"):
            old.unlink()
        for material in materials:
            clean = {k: v for k, v in material.items() if not k.startswith("_")}
            (PROFILE_MATERIALS_DIR / f"{material['material_name']}.json").write_text(json.dumps(clean, indent=2), encoding="utf-8")
        install_studio_materials()

    peak = float(np.max(delta))
    core_radius = float(r_um[np.argmax(delta < 0.5 * peak)]) if peak > 0 else 0.0
    na = math.sqrt(max((cladding_index + peak) ** 2 - cladding_index**2, 0.0))
    stair_values = np.zeros_like(r_um)
    for lo, hi, v in merged:
        stair_values[(r_um >= lo) & (r_um <= hi)] = v
    rms = float(np.sqrt(np.mean((stair_values[inside] - delta[inside]) ** 2)))
    return {
        "geometry": geometry.model_dump(),
        "materials": [
            {
                "material_id": m["material_name"],
                "delta_n": round(m["Re_n"] - cladding_index, 6),
                "index": m["Re_n"],
                "dopant": m["_dopant"],
                "wt_percent": round(m["_wt_percent"], 3),
                "v_longitudinal_m_s": round(m["_v_longitudinal"], 1),
            }
            for m in materials
        ],
        "profile": {
            "r_um": [round(float(x), 4) for x in r_um],
            "delta_n": [round(float(x), 7) for x in delta],
            "stair_delta_n": [round(float(x), 7) for x in stair_values],
        },
        "diagnostics": {
            "source_units": parsed["units"],
            "source_meta": parsed["meta"],
            "values_are_absolute_index": absolute,
            "cladding_reference_raw": clad_ref,
            "detected_center": folded["center"],
            "detected_edge_radius": folded["edge_radius"],
            "scale_um_per_source_unit": scale,
            "side_asymmetry_max_dn": folded["asymmetry"],
            "peak_delta_n": peak,
            "core_half_max_radius_um": round(core_radius, 3),
            "numerical_aperture": round(na, 4),
            "v_number_1550": round(2 * math.pi * core_radius * na / 1.55, 3) if core_radius else None,
            "rings_used": len(merged),
            "feature_radius_um": round(feature_radius, 3),
            "staircase_rms_delta_n": rms,
            "assumptions": [
                "Delta-n is taken relative to the median of the outer cladding (55-95 % of the edge radius); that cladding is modelled as the base silica index.",
                "Rings are fitted only inside the feature radius; beyond it the fibre is uniform cladding.",
                "Profile measured on the preform is scaled linearly to the fibre diameter (ideal draw, no diffusion).",
                "Delta-n is assumed wavelength-independent (measurement wavelength vs 1550 nm not corrected).",
                "Rings with dn>0 are modelled as GeO2-doped, dn<0 as F-doped silica (Jen et al. 1986); co-doping cannot be distinguished from the index alone.",
                "Shear velocity scales with longitudinal velocity; density equals silica.",
            ],
        },
    }


def codoped_material(name: str, wt_percent: dict[str, float], *, velocity_scale: float = 1.0, comment: str = "") -> dict[str, Any]:
    """NumBAT material for silica co-doped with several oxides (Jen et al. 1986,
    linear and additive per wt%). Shear velocity follows the longitudinal
    change, density and photoelastic constants stay at silica values."""
    dn_rel = sum(DOPANTS[d]["dn_rel_per_wt"] * w for d, w in wt_percent.items())
    v_factor = (1.0 + sum(DOPANTS[d]["dvl_rel_per_wt"] * w for d, w in wt_percent.items())) * velocity_scale
    rho = SILICA["rho"]
    c11 = SILICA["c11"] * v_factor**2
    c44 = SILICA["c44"] * v_factor**2
    label = " + ".join(f"{w:.2f} wt% {d}" for d, w in wt_percent.items() if w)
    return {
        "material_name": name,
        "format": "NumBATMaterial-fmt-2.0",
        "chemical": f"SiO2: {label or 'undoped'}",
        "author": "NumBAT Studio",
        "date": "generated",
        "institution": "Local workspace",
        "doi": "10.1109/T-UFFC.1986.26878 (doping coefficients)",
        "comment": comment or f"Co-doped silica ({label}); V_L x{v_factor:.4f}; density and photoelastic constants of silica.",
        "Re_n": round(SILICA["n"] * (1.0 + dn_rel), 6),
        "Im_n": 0.0,
        "s": rho,
        "crystal_class": "Isotropic",
        "crystal_sym": "no sym",
        "c_11": round(c11, -6),
        "c_12": round(c11 - 2 * c44, -6),
        "c_44": round(c44, -6),
        "p_11": SILICA["p11"],
        "p_12": SILICA["p12"],
        "p_44": SILICA["p44"],
        "eta_11": 0.0,
        "eta_12": 0.0,
        "eta_44": 0.0,
    }
