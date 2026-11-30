"""Fast 1-D radial (scalar) estimate of the dominant SBS acoustic mode.

Same approximation as Koyamada et al., JLT 22, 631 (2004):
  optical LP01:   (1/r)(r E')' + k^2 (n(r)^2 - n_eff^2) E = 0
  acoustic L0m:   (1/r)(r u')' + (Omega^2 / V_L(r)^2 - q^2) u = 0,   q = 2 beta (backward SBS)
with u' = 0 at the free outer surface. Solved by finite differences on a
radial grid (milliseconds). The mode with the largest optical-acoustic
overlap  |<E^2, u>|^2 / <u, rho u>  is the predicted Brillouin peak.

Used to centre NumBAT's full vectorial acoustic solve (so a few windows
suffice) and as a physics feature for the surrogate network.
"""
from __future__ import annotations

import math
from typing import Sequence

import numpy as np
from scipy.linalg import eigh_tridiagonal
from scipy.sparse import diags
from scipy.sparse.linalg import eigsh


def _grid(radii: Sequence[float], values: Sequence[float], r_max: float, n: int) -> tuple[np.ndarray, np.ndarray]:
    r = (np.arange(n) + 0.5) * (r_max / n)  # cell centres (avoids r = 0)
    out = np.empty(n)
    edges = list(radii)
    for i, ri in enumerate(r):
        k = next((j for j, e in enumerate(edges) if ri <= e), len(edges) - 1)
        out[i] = values[k]
    return r, out


def _laplacian(r: np.ndarray, outer: str) -> tuple[np.ndarray, np.ndarray]:
    """Symmetric FD form of -(1/r)(r f')' as (diag, off) for the weighted problem."""
    h = r[1] - r[0]
    rp = r + h / 2
    rm = r - h / 2
    rm[0] = 0.0  # symmetry at the axis
    main = (rp + rm) / h**2
    if outer == "neumann":
        main[-1] = rm[-1] / h**2
    off = -rp[:-1] / h**2
    return main, off  # multiply by r-weighting: A = W^-1 K with W = diag(r)


def estimate(
    radii_um: Sequence[float],
    n: Sequence[float],
    v_l: Sequence[float],
    rho: Sequence[float],
    wavelength_nm: float,
    *,
    points: int = 1200,
    acoustic_modes: int = 150,
) -> dict[str, float]:
    """radii_um: outer radius of each layer (last = solve boundary)."""
    r_max = float(radii_um[-1])
    r, nn = _grid(radii_um, n, r_max, points)
    _, vv = _grid(radii_um, v_l, r_max, points)
    _, rr = _grid(radii_um, rho, r_max, points)
    rs = r * 1e-6
    k0 = 2 * math.pi / (wavelength_nm * 1e-9)

    # ---- optical: K E = r k0^2 n^2 E ... solve symmetric form for beta^2 ----
    main, off = _laplacian(rs, "dirichlet")
    w = rs
    d = main / w - k0**2 * nn**2          # -(1/r)(rE')' - k0^2 n^2 E = -beta^2 E
    s = 1 / np.sqrt(w)
    off_sym = off * s[:-1] * s[1:]
    vals, vecs = eigh_tridiagonal(main * s * s - k0**2 * nn**2, off_sym, select="i", select_range=(0, 0))
    beta2 = -vals[0]
    n_eff = math.sqrt(beta2) / k0 if beta2 > 0 else float("nan")
    e = vecs[:, 0] * s
    intensity = e**2

    # ---- acoustic: -(1/r)(r u')' + q^2 u = Omega^2 u / V^2 ----
    q = 2 * math.sqrt(max(beta2, 0.0))
    main_a, off_a = _laplacian(rs, "neumann")
    # generalized symmetric problem  (K + q^2 W) u = Omega^2 (W / V^2) u
    k_mat = diags([off_a, main_a + q**2 * w, off_a], [-1, 0, 1], format="csc")
    m_mat = diags([w / vv**2], [0], format="csc")
    # centre the search on the optical-intensity-weighted velocity
    v_weighted = math.sqrt(float(np.sum(intensity * vv**2 * w) / np.sum(intensity * w)))
    sigma = (q * v_weighted) ** 2
    count = min(acoustic_modes, points - 2)
    vals_a, vecs_a = eigsh(k_mat, k=count, M=m_mat, sigma=sigma, which="LM")
    best = None
    for lam, u in zip(vals_a, vecs_a.T):
        if lam <= 0:
            continue
        overlap = float(np.sum(intensity * u * w)) ** 2 / (float(np.sum(intensity**2 * w)) * float(np.sum(rr * u**2 * w)))
        if best is None or overlap > best[0]:
            best = (overlap, math.sqrt(lam) / (2 * math.pi), u)
    overlap, f, u_best = best if best else (0.0, float("nan"), None)
    # optical effective area and dimensionless acousto-optic overlap (Ruffin et al., Opt. Lett. 30, 3123 (2005))
    aeff = 2 * math.pi * float(np.sum(intensity * w)) ** 2 / float(np.sum(intensity**2 * w)) * (rs[1] - rs[0])
    ao = (float(np.sum(intensity * u_best * w)) ** 2 / (float(np.sum(intensity**2 * w)) * float(np.sum(u_best**2 * w)))
          if u_best is not None else 0.0)
    span = (math.sqrt(max(vals_a)) - math.sqrt(max(min(vals_a), 0))) / (2 * math.pi)
    return {"n_eff": n_eff, "q_per_m": q, "bfs_hz": f, "overlap": overlap, "searched_span_hz": span,
            "aeff_um2": aeff * 1e12, "ao_overlap": ao}
