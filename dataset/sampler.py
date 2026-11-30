"""Random fibre designs covering every concentric profile NumBAT can mesh.

A design = wavelength + up to 14 rings (core outward) + cladding, each ring a
glass composition (wt% GeO2, F, Al2O3, P2O5, B2O3, TiO2 in silica). Five
families, mixed by weight, so the network sees both the common designs and
the long tail:

    step        single core, any dopant mix (SMF, LMA, Al/Ge, P-doped, ...)
    w_trench    core + depressed/raised rings (W, trench-assisted, ring-assisted)
    multi_ring  2-14 rings with independent random compositions
    graded      alpha-profile (1 <= alpha <= 10) staircased into 6-14 rings
    smooth      random smooth delta-n profile (like measured preforms) staircased

Every design is reproducible from (seed, index): sample(i) always returns the
same design, so shards can be generated independently on any machine.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

FAMILIES = {"step": 0.30, "w_trench": 0.20, "multi_ring": 0.20, "graded": 0.15, "smooth": 0.15}
MAX_RINGS = 14  # + cladding = 15 = NumBAT onion limit
CLADDING_RADIUS_UM = 62.5
# Upper bounds (wt%) chosen from fabricated fibres in the literature ("all")
LIMITS = {"GeO2": 20.0, "F": 2.5, "Al2O3": 10.0, "P2O5": 12.0, "B2O3": 6.0, "TiO2": 3.0}
# Design spaces. "validated" (default) keeps the training data inside the range the
# simulation was checked against published measurements (validation/results):
#   GeO2 <= 20 wt%  Nikles 1997 series (to 17.65 mol% = 27 wt%), SMF-28 (Deroh), Ruffin
#   F    <= 2.5 wt% pure-silica-core fibre (Nikles); index/velocity from Jen
#   P2O5 <= 6 wt%   (2.7 mol%) around the calibrated 2.2 mol% fibre (Tsvetkov 2023)
#   Al2O3 <= 6 wt%  (3.6 mol%) coefficients from Tsvetkov 2023 Table 1 (no held-out fibre yet)
#   B2O3, TiO2: no fibre data -> excluded
DOPANT_SETS = {
    "validated": {"GeO2": 20.0, "F": 2.5, "Al2O3": 6.0, "P2O5": 6.0},
    "all": dict(LIMITS),
}
GE_DN_PER_WT = 0.056e-2 * 1.444  # used only to turn a target delta-n into a composition
F_DN_PER_WT = -0.31e-2 * 1.444


def _rng(seed: int, index: int) -> np.random.Generator:
    digest = hashlib.sha256(f"{seed}:{index}".encode()).digest()
    return np.random.default_rng(int.from_bytes(digest[:8], "little"))


KINDS = {"ge": 0.30, "ge_al": 0.15, "al": 0.08, "p": 0.07, "ge_p": 0.07, "ge_f": 0.08, "f": 0.10, "b": 0.05, "ti": 0.03, "mixed": 0.07}
KIND_NEEDS = {"ge_al": ["GeO2", "Al2O3"], "al": ["Al2O3"], "p": ["P2O5"], "ge_p": ["GeO2", "P2O5"], "ge_f": ["GeO2", "F"],
              "f": ["F"], "b": ["B2O3"], "ti": ["TiO2"], "ge": ["GeO2"], "mixed": ["GeO2"]}


def _pick(rng: np.random.Generator, weights: dict[str, float], limits: dict[str, float]) -> str:
    kinds = [k for k in weights if all(d in limits for d in KIND_NEEDS[k])]
    w = np.array([weights[k] for k in kinds], dtype=float)
    return str(rng.choice(kinds, p=w / w.sum()))


def _random_composition(rng: np.random.Generator, *, guiding: bool | None = None, limits: dict[str, float] | None = None) -> dict[str, float]:
    """A random dopant mix; `guiding` biases towards raising/lowering the index."""
    limits = limits or LIMITS
    comp: dict[str, float] = {}
    kind = _pick(rng, KINDS, limits)
    if guiding is False:
        kind = _pick(rng, {"f": 0.6, "b": 0.2, "ge_f": 0.2}, limits)

    def u(d: str, lo: float = 0.0, hi: float | None = None) -> float:
        return float(rng.uniform(lo, hi if hi is not None else limits[d]))
    if kind in ("ge", "ge_al", "ge_p", "ge_f", "mixed"):
        comp["GeO2"] = u("GeO2", 0.3)
    if kind in ("ge_al", "al") or (kind == "mixed" and "Al2O3" in limits):
        comp["Al2O3"] = u("Al2O3", 0.2)
    if kind in ("p", "ge_p") or (kind == "mixed" and "P2O5" in limits):
        comp["P2O5"] = u("P2O5", 0.2)
    if (kind in ("ge_f", "f") or (kind == "mixed" and rng.random() < 0.3)) and "F" in limits:
        comp["F"] = u("F", 0.05)
    if kind == "b":
        comp["B2O3"] = u("B2O3", 0.2)
    if (kind == "ti" or (kind == "mixed" and rng.random() < 0.2)) and "TiO2" in limits:
        comp["TiO2"] = u("TiO2", 0.05)
    return {k: round(v, 4) for k, v in comp.items()}


def _dn_to_composition(dn: float, rng: np.random.Generator, limits: dict[str, float] | None = None) -> dict[str, float]:
    limits = limits or LIMITS
    if abs(dn) < 2e-5:
        return {}
    if dn > 0:
        ge = min(dn / GE_DN_PER_WT, limits["GeO2"])
        comp = {"GeO2": round(ge, 4)}
        if rng.random() < 0.15 and "Al2O3" in limits:  # occasional Al co-doping at the same index
            share = rng.uniform(0.1, 0.9)
            comp = {"GeO2": round(ge * (1 - share), 4), "Al2O3": round(min(ge * share * 0.056 / 0.0888, limits["Al2O3"]), 4)}
        return comp
    return {"F": round(min(dn / F_DN_PER_WT, limits["F"]), 4)}


def _staircase(r: np.ndarray, dn: np.ndarray, rings: int) -> list[tuple[float, float]]:
    edges = np.linspace(0, r[-1], rings + 1)[1:]
    out = []
    lo = 0.0
    for hi in edges:
        mask = (r >= lo) & (r <= hi)
        out.append((float(hi), float(dn[mask].mean()) if mask.any() else 0.0))
        lo = hi
    return out


def sample(seed: int, index: int, dopant_set: str = "validated", space: str = "realistic") -> dict[str, Any]:
    """space 'realistic' (default): manufacturable fibre classes (dataset/realistic.py);
    'random': the free-form families below (every concentric profile, long tail)."""
    if space == "realistic":
        from realistic import sample_realistic
        d = sample_realistic(seed, index, _rng(seed, index))
        return {"id": f"r{seed}-{index:09d}", "seed": seed, "index": index, "space": "realistic", "dopant_set": "validated", **d}
    limits = DOPANT_SETS[dopant_set]
    rng = _rng(seed, index)
    family = rng.choice(list(FAMILIES), p=list(FAMILIES.values()))
    wavelength = float(rng.choice([1064.0, 1310.0, 1550.0])) if rng.random() < 0.5 else round(float(rng.uniform(1000, 1700)), 1)
    rings: list[dict[str, Any]] = []
    cladding: dict[str, float] = {}
    if rng.random() < 0.12:  # doped cladding (e.g. F-doped for pure-silica-core fibres)
        cladding = _random_composition(rng, guiding=False, limits=limits)

    if family == "step":
        core_r = float(np.exp(rng.uniform(np.log(1.5), np.log(15.0))))
        rings.append({"outer_radius_um": round(core_r, 4), "composition": _random_composition(rng, limits=limits)})
    elif family == "w_trench":
        core_r = float(rng.uniform(2.0, 10.0))
        rings.append({"outer_radius_um": round(core_r, 4), "composition": _random_composition(rng, guiding=True, limits=limits)})
        r = core_r
        for _ in range(int(rng.integers(1, 4))):
            r += float(rng.uniform(0.5, 8.0))
            rings.append({"outer_radius_um": round(r, 4), "composition": _random_composition(rng, guiding=bool(rng.random() < 0.4), limits=limits)})
    elif family == "multi_ring":
        n = int(rng.integers(2, MAX_RINGS + 1))
        r = 0.0
        for _ in range(n):
            r += float(rng.uniform(0.3, 4.0))
            rings.append({"outer_radius_um": round(r, 4), "composition": _random_composition(rng, limits=limits)})
    else:
        a = float(rng.uniform(2.0, 15.0))
        n = int(rng.integers(6, MAX_RINGS + 1))
        rr = np.linspace(0, a, 400)
        if family == "graded":
            alpha = float(rng.uniform(1.0, 10.0))
            dn = float(rng.uniform(0.002, 0.02)) * (1 - (rr / a) ** alpha)
        else:  # smooth random profile: sum of a few Gaussian bumps/dips
            dn = np.zeros_like(rr)
            for _ in range(int(rng.integers(1, 5))):
                c, w, h = rng.uniform(0, a), rng.uniform(0.3, a / 2), rng.uniform(-0.004, 0.015)
                dn += h * np.exp(-((rr - c) / w) ** 2)
        for hi, v in _staircase(rr, dn, n):
            rings.append({"outer_radius_um": round(hi, 4), "composition": _dn_to_composition(v, rng, limits)})

    rings = rings[:MAX_RINGS]
    if rings[-1]["outer_radius_um"] >= CLADDING_RADIUS_UM - 1:
        rings = [r for r in rings if r["outer_radius_um"] < CLADDING_RADIUS_UM - 1]
    return {
        "id": f"s{seed}-{index:09d}" + ("" if dopant_set == "validated" else f"-{dopant_set}"),
        "dopant_set": dopant_set,
        "space": "random",
        "seed": seed,
        "index": index,
        "family": str(family),
        "wavelength_nm": wavelength,
        "rings": rings,
        "cladding": {"outer_radius_um": CLADDING_RADIUS_UM, "composition": cladding},
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Write fibre design specs (JSONL).")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--count", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--space", choices=["realistic", "random"], default="realistic",
                    help="realistic (default): manufacturable fibre classes; random: free-form profiles")
    ap.add_argument("--dopant-set", choices=sorted(DOPANT_SETS), default="validated",
                    help="validated (default): only the composition range checked against papers; all: every dopant")
    a = ap.parse_args()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with a.out.open("w") as fh:
        for i in range(a.start, a.start + a.count):
            fh.write(json.dumps(sample(a.seed, i, a.dopant_set, a.space)) + "\n")
    print(f"wrote {a.count} designs to {a.out}")


if __name__ == "__main__":
    main()
