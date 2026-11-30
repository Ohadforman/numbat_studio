"""Manufacturable fibre designs (what a fibre maker actually draws).

Each family is parameterised the way the product is specified (core radius, relative
index difference Delta, trench/ring geometry, NA) with ranges taken from the ITU-T
recommendations and public data sheets of the corresponding fibre class:

  smf_matched      G.652.D matched cladding      a 4.0-4.7 um, Delta 0.31-0.40 %
  smf_depressed    G.652 depressed inner clad    core Delta 0.25-0.33 %, inner clad -0.03..-0.12 %, b/a 4-7
  bend_trench      G.657.A2/B3 trench-assisted   a 3.8-4.6 um, Delta 0.33-0.48 %, gap 0.8-4 um, trench 2-8 um, -0.15..-0.70 %
  ull_psc          G.654 pure-silica core        F cladding -0.20..-0.40 %, a 4.8-6.8 um (Aeff 110-150 um2)
  nzdsf            G.655 core + ring             peak Delta 0.60-0.95 % (triangle/trapezoid/alpha 3), a 2.8-3.8 um, ring 0.1-0.35 %
  hi1060           HI1060 / HI1060-FLEX class    a 1.6-3.0 um, Delta 0.45-1.10 %
  hnlf             highly nonlinear, W profile   a 1.9-2.8 um, Delta 0.95-1.1 % (validated Ge limit), F trench
  lma_passive      LMA step (10/130 .. 30/250)   a 5-15 um, NA 0.055-0.095
  lma_gain_host    Al/P(/Ge) host (Yb-like)      a 5-15 um, NA 0.06-0.09 from Al2O3 + P2O5 (+GeO2)
  lma_pedestal     core inside raised pedestal   core NA 0.06-0.08 over pedestal, pedestal Delta 0.1-0.3 %
  sbs_algE         SBS-suppressed Al/Ge co-doped core, Al share 0.2-0.9 of the index step
  sbs_ring         SBS-suppressed acoustically segmented core (2-4 Ge rings of different V_L)
  gi_fmf           graded-index few-mode         a 6-12 um, alpha 1.9-2.2, Delta 0.4-1.0 % (+ optional trench)

Manufacturing realism on every design: dopant diffusion at interfaces (Gaussian, sigma
0.05-0.40 um), optional MCVD central dip (50 % of MCVD-type cores), Delta and radius drawn
inside the class range plus a +-3 % process tolerance; the continuous Delta-n(r) profile is
staircased into <= 14 rings (NumBAT onion limit) on a grid that keeps every interface.
Compositions stay inside the validated dopant set (dataset/sampler.py DOPANT_SETS).
"""
from __future__ import annotations

import math
from typing import Any, Callable

import numpy as np

N_SILICA = {1064.0: 1.4496, 1310.0: 1.4467, 1550.0: 1.4440}
K_N = {"GeO2": 0.056e-2, "F": -0.31e-2, "Al2O3": 0.0888e-2, "P2O5": 0.0267e-2}  # relative index per wt% (glass.py)
LIM = {"GeO2": 20.0, "F": 2.5, "Al2O3": 6.0, "P2O5": 6.0}
MAX_RINGS = 14
NS = 1.444  # nominal silica index used to turn Delta into Delta-n

FAMILIES: dict[str, float] = {
    "smf_matched": 0.13, "smf_depressed": 0.06, "bend_trench": 0.12, "ull_psc": 0.07, "nzdsf": 0.07,
    "hi1060": 0.07, "hnlf": 0.04, "lma_passive": 0.10, "lma_gain_host": 0.08, "lma_pedestal": 0.04,
    "sbs_algE": 0.10, "sbs_ring": 0.06, "gi_fmf": 0.06,
}
WAVELENGTHS = {  # operating bands of each class
    "smf_matched": [1310.0, 1550.0, 1625.0], "smf_depressed": [1310.0, 1550.0], "bend_trench": [1310.0, 1550.0, 1625.0],
    "ull_psc": [1550.0], "nzdsf": [1550.0, 1590.0], "hi1060": [1030.0, 1064.0, 1080.0], "hnlf": [1550.0],
    "lma_passive": [1030.0, 1064.0, 1550.0], "lma_gain_host": [1030.0, 1064.0, 1080.0], "lma_pedestal": [1064.0],
    "sbs_algE": [1064.0, 1550.0], "sbs_ring": [1064.0, 1550.0], "gi_fmf": [1310.0, 1550.0],
}


def dn(delta_pct: float) -> float:
    return NS * delta_pct / 100.0


def ge_for(dn_: float) -> float:
    return max(0.0, dn_) / (NS * K_N["GeO2"])


def f_for(dn_: float) -> float:
    return max(0.0, -dn_) / (NS * -K_N["F"])


# ---------------------------------------------------------------- profile = list of segments
# A segment: (r_inner, r_outer, kind, params). kind "const": composition dict; "func": callable r -> composition
Segment = tuple[float, float, str, Any]


def _tol(rng, x: float, rel: float = 0.03) -> float:
    return float(x * (1 + rng.uniform(-rel, rel)))


def _core_shape(rng, a: float, d_core: float, shape: str) -> Callable[[np.ndarray], np.ndarray]:
    if shape == "step":
        return lambda r: np.where(r <= a, d_core, 0.0)
    if shape == "triangle":
        return lambda r: np.where(r <= a, d_core * (1 - r / a), 0.0)
    if shape == "trapezoid":
        top = rng.uniform(0.3, 0.7)
        return lambda r: np.where(r <= a * top, d_core, np.where(r <= a, d_core * (a - r) / (a * (1 - top)), 0.0))
    alpha = shape
    return lambda r: np.where(r <= a, d_core * (1 - (r / a) ** float(alpha)), 0.0)


def design(rng: np.random.Generator, family: str) -> dict[str, Any]:
    """Returns {'profile': f(r) -> {dopant: wt%}, 'r_max': um, 'edges': [...], 'params': {...}, 'mcvd': bool}."""
    p: dict[str, Any] = {}
    edges: list[float] = []
    ge_extra: Callable[[np.ndarray], dict] | None = None

    if family in ("smf_matched", "smf_depressed", "bend_trench"):
        a = _tol(rng, rng.uniform(3.8, 4.7) if family == "bend_trench" else rng.uniform(4.0, 4.7))
        d = _tol(rng, rng.uniform(0.33, 0.48) if family == "bend_trench" else rng.uniform(0.31, 0.40) if family == "smf_matched" else rng.uniform(0.25, 0.33))
        p.update(a_um=a, delta_core_pct=d)
        core = _core_shape(rng, a, dn(d), "step")
        layers = [core]
        edges = [a]
        r_max = a + 4
        if family == "smf_depressed":
            b = a * rng.uniform(4, 7); di = rng.uniform(-0.12, -0.03)
            p.update(b_um=b, delta_inner_clad_pct=di)
            layers.append(lambda r, a=a, b=b, di=di: np.where((r > a) & (r <= b), dn(di), 0.0))
            edges.append(b); r_max = b + 3
        if family == "bend_trench":
            g = rng.uniform(0.8, 4.0); w = rng.uniform(2.0, 8.0); dt = rng.uniform(-0.70, -0.15)
            p.update(gap_um=g, trench_width_um=w, delta_trench_pct=dt)
            layers.append(lambda r, r1=a + g, r2=a + g + w, dt=dt: np.where((r > r1) & (r <= r2), dn(dt), 0.0))
            edges += [a + g, a + g + w]; r_max = a + g + w + 3
        prof = lambda r, L=layers: sum(f(r) for f in L)
        mcvd = True

    elif family == "ull_psc":
        a = _tol(rng, rng.uniform(4.8, 6.8)); dc = rng.uniform(-0.40, -0.20)
        p.update(a_um=a, delta_clad_pct=dc)
        prof = lambda r: np.where(r <= a, 0.0, dn(dc))
        edges = [a]; r_max = a + 4
        mcvd = False  # VAD/OVD: no central dip

    elif family == "nzdsf":
        a = _tol(rng, rng.uniform(2.8, 3.8)); d = _tol(rng, rng.uniform(0.60, 0.95))
        shape = str(rng.choice(["triangle", "trapezoid", "3"]))
        r1 = a + rng.uniform(1.5, 4.0); w = rng.uniform(1.0, 2.5); dr = rng.uniform(0.10, 0.35)
        dd = rng.uniform(-0.10, 0.0)
        p.update(a_um=a, delta_core_pct=d, core_shape=shape, ring_start_um=r1, ring_width_um=w, delta_ring_pct=dr, delta_gap_pct=dd)
        core = _core_shape(rng, a, dn(d), shape)
        prof = lambda r: core(r) + np.where((r > a) & (r <= r1), dn(dd), 0.0) + np.where((r > r1) & (r <= r1 + w), dn(dr), 0.0)
        edges = [a, r1, r1 + w]; r_max = r1 + w + 3
        mcvd = True

    elif family == "hi1060":
        flex = rng.random() < 0.4
        a = _tol(rng, rng.uniform(1.6, 2.1) if flex else rng.uniform(2.4, 3.0))
        d = _tol(rng, rng.uniform(0.9, 1.1) if flex else rng.uniform(0.45, 0.60))
        p.update(a_um=a, delta_core_pct=d, flex=flex)
        prof = _core_shape(rng, a, dn(d), "step"); edges = [a]; r_max = a + 4
        mcvd = True

    elif family == "hnlf":
        # real HNLF use Delta 2-3 %; inside the validated GeO2 range (<= 20 wt% ~ 1.12 %) the
        # core must be larger to guide: a 1.9-2.8 um, step or alpha >= 3
        a = _tol(rng, rng.uniform(1.9, 2.8)); d = rng.uniform(0.95, 1.1)
        shape = str(rng.choice(["step", "3", "5"]))
        g = rng.uniform(0.0, 1.0); w = rng.uniform(1.0, 3.0); dt = rng.uniform(-0.6, -0.2)
        p.update(a_um=a, delta_core_pct=d, core_shape=shape, gap_um=g, trench_width_um=w, delta_trench_pct=dt)
        core = _core_shape(rng, a, dn(d), shape)
        prof = lambda r: core(r) + np.where((r > a + g) & (r <= a + g + w), dn(dt), 0.0)
        edges = [a, a + g, a + g + w]; r_max = a + g + w + 3
        mcvd = True

    elif family in ("lma_passive", "lma_gain_host", "lma_pedestal", "sbs_algE", "sbs_ring"):
        a = _tol(rng, float(rng.choice([5.0, 6.0, 7.5, 10.0, 12.5, 15.0])) if family != "sbs_ring" else rng.uniform(4.0, 10.0))
        na = rng.uniform(0.055, 0.095) if family == "lma_passive" else rng.uniform(0.06, 0.09)
        dcore = na**2 / (2 * NS)  # Delta-n of the core (NA^2 = n1^2 - n2^2)
        p.update(a_um=a, na=na)
        edges = [a]; r_max = a + 4
        mcvd = True
        if family == "lma_passive":
            prof = lambda r: np.where(r <= a, dcore, 0.0)
        elif family == "lma_gain_host":
            share_p = rng.uniform(0.0, 0.6); share_ge = rng.uniform(0.0, 0.3)
            p.update(p2o5_index_share=share_p, ge_index_share=share_ge)
            al = (1 - share_p - share_ge) * dcore / (NS * K_N["Al2O3"]); ph = share_p * dcore / (NS * K_N["P2O5"]); ge = share_ge * dcore / (NS * K_N["GeO2"])
            comp = {"Al2O3": al, "P2O5": ph, "GeO2": ge}
            ge_extra = lambda r, comp=comp: comp  # explicit composition (not a Ge-only index)
            prof = lambda r: np.where(r <= a, 1.0, 0.0)  # marker: composition from ge_extra
        elif family == "lma_pedestal":
            pr = a * rng.uniform(1.4, 2.5); dp = dn(rng.uniform(0.10, 0.30))
            p.update(pedestal_um=pr, delta_pedestal_pct=dp / NS * 100)
            prof = lambda r: np.where(r <= a, dp + dcore, np.where(r <= pr, dp, 0.0))
            edges = [a, pr]; r_max = pr + 4
        elif family == "sbs_algE":
            share = rng.uniform(0.2, 0.9)
            p.update(al_index_share=share)
            al = share * dcore / (NS * K_N["Al2O3"]); ge = (1 - share) * dcore / (NS * K_N["GeO2"])
            comp = {"Al2O3": al, "GeO2": ge}
            ge_extra = lambda r, comp=comp: comp
            prof = lambda r: np.where(r <= a, 1.0, 0.0)
        else:  # sbs_ring: concentric Ge rings with different concentration (acoustic velocity), same mean index
            n = int(rng.integers(2, 5))
            radii = np.sort(rng.uniform(0.15, 1.0, n - 1)) * a
            levels = dcore * rng.uniform(0.4, 1.6, n)
            p.update(rings=n, ring_radii_um=[round(float(x), 3) for x in radii], ring_delta_n=[round(float(x), 6) for x in levels])
            bounds = list(radii) + [a]
            prof = lambda r: np.select([r <= b for b in bounds], list(levels), 0.0)
            edges = bounds

    elif family == "gi_fmf":
        a = _tol(rng, rng.uniform(6.0, 12.0)); d = rng.uniform(0.4, 1.0); alpha = rng.uniform(1.9, 2.2)
        trench = rng.random() < 0.5
        p.update(a_um=a, delta_core_pct=d, alpha=alpha, trench=trench)
        core = _core_shape(rng, a, dn(d), alpha)
        if trench:
            g = rng.uniform(0.5, 2.0); w = rng.uniform(2.0, 5.0); dt = rng.uniform(-0.5, -0.2)
            p.update(gap_um=g, trench_width_um=w, delta_trench_pct=dt)
            prof = lambda r: core(r) + np.where((r > a + g) & (r <= a + g + w), dn(dt), 0.0)
            edges = [a, a + g, a + g + w]; r_max = a + g + w + 3
        else:
            prof = core; edges = [a]; r_max = a + 4
        mcvd = True
    else:
        raise ValueError(family)

    return {"profile": prof, "explicit": ge_extra, "edges": edges, "r_max": r_max, "params": p, "mcvd": mcvd}


def _composition(dn_val: float, explicit: dict | None, marker: float) -> dict[str, float]:
    if explicit is not None:
        if marker <= 0.5:
            return {}
        return {k: round(min(v * marker, LIM[k]), 4) for k, v in explicit.items() if v * marker > 1e-4}
    if dn_val > 2e-6:
        return {"GeO2": round(min(ge_for(dn_val), LIM["GeO2"]), 4)}
    if dn_val < -2e-6:
        return {"F": round(min(f_for(dn_val), LIM["F"]), 4)}
    return {}


def build(rng: np.random.Generator, family: str) -> tuple[list[dict], dict, dict]:
    d = design(rng, family)
    r = np.linspace(0.0, d["r_max"], 3000)
    prof = np.asarray(d["profile"](r), dtype=float)
    explicit = d["explicit"]({}) if d["explicit"] else None
    # manufacturing: diffusion + MCVD central dip
    sigma = float(rng.uniform(0.05, 0.40))
    dip = None
    if d["mcvd"] and explicit is None and rng.random() < 0.5:
        depth, width = float(rng.uniform(0.2, 0.6)), float(rng.uniform(0.25, 0.9))
        prof = prof * (1 - depth * np.exp(-(r / width) ** 2))
        dip = {"depth": round(depth, 3), "width_um": round(width, 3)}
    h = r[1] - r[0]
    k = np.arange(-int(4 * sigma / h) - 1, int(4 * sigma / h) + 2) * h
    kern = np.exp(-0.5 * (k / sigma) ** 2); kern /= kern.sum()
    m = len(kern) // 2
    padded = np.concatenate([prof[1:m + 1][::-1], prof, np.full(m, prof[-1])])  # even at r = 0, constant outside
    prof = np.convolve(padded, kern, mode="valid")
    d["params"].update(diffusion_sigma_um=round(sigma, 3), central_dip=dip)

    # staircase: keep design interfaces, split the rest where the profile changes most
    edges = sorted({round(e, 4) for e in d["edges"] if 0 < e < d["r_max"]})
    budget = MAX_RINGS - len(edges)
    grad = np.abs(np.gradient(prof, r))
    extra: list[float] = []
    if budget > 0 and grad.max() > 0:
        cdf = np.cumsum(grad + 1e-3 * grad.max()); cdf /= cdf[-1]
        for qv in np.linspace(0, 1, budget + 2)[1:-1]:
            e = float(r[np.searchsorted(cdf, qv)])
            if all(abs(e - x) > 0.25 for x in edges + extra) and e > 0.2:
                extra.append(round(e, 4))
    bounds = sorted(edges + extra)[:MAX_RINGS]
    if not bounds or bounds[-1] < d["r_max"] - 1.5:
        bounds = bounds[: MAX_RINGS - 1] + [round(d["r_max"] - 1.0, 4)]
    rings = []
    lo = 0.0
    for hi in bounds:
        m = (r >= lo) & (r <= hi)
        v = float(prof[m].mean()) if m.any() else 0.0
        rings.append({"outer_radius_um": hi, "composition": _composition(v, explicit, v if explicit else 0)})
        lo = hi
    clad_dn = float(prof[-1])
    cladding = _composition(clad_dn, None, 0)  # e.g. F cladding of pure-silica-core fibres
    # merge identical neighbours (keeps the stack small)
    merged: list[dict] = []
    for ring in rings:
        if merged and merged[-1]["composition"] == ring["composition"]:
            merged[-1]["outer_radius_um"] = ring["outer_radius_um"]
        else:
            merged.append(ring)
    if merged and merged[-1]["composition"] == cladding:
        merged.pop()
    return merged, cladding, d["params"]


def sample_realistic(seed: int, index: int, rng: np.random.Generator) -> dict[str, Any]:
    family = str(rng.choice(list(FAMILIES), p=np.array(list(FAMILIES.values())) / sum(FAMILIES.values())))
    wl = float(rng.choice(WAVELENGTHS[family]))
    rings, cladding, params = build(rng, family)
    if not rings:  # e.g. fully diffused tiny feature: fall back to the nominal core
        rings = [{"outer_radius_um": round(params.get("a_um", 4.5), 4), "composition": {"GeO2": 5.0}}]
    clad_r = 62.5 if not family.startswith(("lma", "sbs")) or params.get("a_um", 0) < 10 else float(rng.choice([62.5, 100.0, 125.0]))
    return {"family": family, "wavelength_nm": wl, "rings": rings, "cladding": {"outer_radius_um": clad_r, "composition": cladding},
            "design_params": {k: (round(v, 5) if isinstance(v, float) else v) for k, v in params.items()}}
