"""Leaky (radiating) longitudinal acoustic modes of a multilayer fibre.

Scalar radial model of the dominant longitudinal acoustic field (same equation as the
Koyamada-type estimator in scalar_modes.py):
    (1/r) d/dr (r du/dr) + (Omega^2 / V(r)^2 - q^2) u = 0 ,   q = 2 beta (backward SBS)
with u and du/dr continuous at every interface. Each layer: u = A J0(k r) + B Y0(k r),
k^2 = Omega^2/V^2 - q^2 (complex). The cladding is unbounded and carries only an
OUTGOING wave H0^(1)(kappa r) (radiation condition, time dependence exp(-i Omega t)).
For a core that guides sound, kappa is imaginary and the root is real (bound mode). For an
acoustically anti-guiding core (e.g. Al2O3, or pure silica inside an F-doped cladding)
the resonance radiates into the cladding and the root is complex:
    f = f_r - i f_i ,  leakage FWHM = 2 f_i  (energy decay rate 2 Im Omega).
This is the textbook leaky-mode treatment (outgoing-wave condition, e.g. Snyder & Love,
Optical Waveguide Theory, ch. 24) applied to the acoustic equation. It replaces the
truncated-domain box modes of the FEM, whose spread does not converge for leaky responses
(validation/results/ensemble_report_antiguided8.md).
"""
from __future__ import annotations

import cmath
import math
from typing import Sequence

import numpy as np
from scipy.special import hankel1, jv, yv


def _layer_fields(k: complex, r: float) -> tuple[np.ndarray, np.ndarray]:
    """[J0, Y0] and their r-derivatives at r for transverse wavenumber k."""
    x = k * r
    f = np.array([jv(0, x), yv(0, x)], dtype=complex)
    df = np.array([-k * jv(1, x), -k * yv(1, x)], dtype=complex)
    return f, df


def characteristic(f_hz: complex, radii_m: Sequence[float], v: Sequence[float], q: float) -> complex:
    """Mismatch between the inner solution and an outgoing cladding wave at the last interface.
    radii_m: outer radius of each inner layer; v: velocities of the inner layers + cladding."""
    om = 2 * math.pi * f_hz
    ks = [cmath.sqrt((om / vj) ** 2 - q * q) for vj in v]
    ks = [k if abs(k) > 1e-12 else 1e-12 + 0j for k in ks]
    # core: J0 only
    coef = np.array([1.0 + 0j, 0.0 + 0j])
    for j, r in enumerate(radii_m):
        f_in, df_in = _layer_fields(ks[j], r)
        u, du = coef @ f_in, coef @ df_in
        if j + 1 < len(radii_m):  # next inner layer: solve [J0 Y0; J0' Y0'] c = [u; u']
            f_out, df_out = _layer_fields(ks[j + 1], r)
            m = np.array([f_out, df_out])
            try:
                coef = np.linalg.solve(m, np.array([u, du]))
            except np.linalg.LinAlgError:
                coef = np.linalg.lstsq(m, np.array([u, du]), rcond=None)[0]
    kc = ks[-1]
    r = radii_m[-1]
    h0, h1 = hankel1(0, kc * r), hankel1(1, kc * r)
    # u' H0 - u (dH0/dr) = u' H0 + u kc H1
    # dimensionless: both terms have units of (1/m) x Hankel amplitude
    return (du * h0 + u * kc * h1) / ((abs(du) + abs(u * kc)) * (abs(h0) + abs(h1)) + 1e-300)


def _secant(fun, x0: complex, x1: complex, tol: float = 1.0, maxit: int = 80) -> complex | None:
    f0, f1 = fun(x0), fun(x1)
    for _ in range(maxit):
        if f1 == f0:
            return None
        x2 = x1 - f1 * (x1 - x0) / (f1 - f0)
        if not np.isfinite(x2):
            return None
        if abs(x2 - x1) < tol:
            return x2
        x0, f0, x1, f1 = x1, f1, x2, fun(x2)
    return None


def leaky_mode(radii_um: Sequence[float], v_l: Sequence[float], wavelength_nm: float, n_eff: float,
               guess_hz: float | None = None) -> dict:
    """radii_um: outer radius of every layer except the cladding; v_l: velocities incl. cladding.

    Returns the L01-like resonance nearest the guess: frequency, leakage FWHM, guided flag.
    """
    q = 4 * math.pi * n_eff / (wavelength_nm * 1e-9)
    radii_m = [r * 1e-6 for r in radii_um]
    v = list(v_l)
    v_core = v[0]
    guess = guess_hz if guess_hz else q * v_core / (2 * math.pi)
    fun = lambda f: characteristic(f, radii_m, v, q)
    # Start at the known resonance (the FEM / 1-D estimate BFS) and accept only a root that
    # stays within `window` of it: other roots are higher-order (L02, ...) resonances.
    window = 3e6 + 5e-4 * guess
    from scipy.optimize import root as _root

    def vec(x):  # x = [Re f, Im f] in MHz offsets from the guess
        d = fun(complex(guess + x[0] * 1e6, x[1] * 1e6))
        return [d.real, d.imag]

    roots = []
    for x0 in ((0.0, 0.0), (0.0, -1.0), (0.0, -5.0), (1.0, -0.5), (-1.0, -0.5), (3.0, -2.0), (-3.0, -2.0)):
        try:
            sol = _root(vec, x0, method="hybr", options={"xtol": 1e-10})
        except (ValueError, FloatingPointError, np.linalg.LinAlgError):
            continue
        z = complex(guess + sol.x[0] * 1e6, sol.x[1] * 1e6)
        if np.isfinite(z) and abs(z.real - guess) < window and z.imag <= 1e3 and abs(fun(z)) < 1e-6:
            roots.append(z)
    if not roots:
        return {"converged": False, "guess_hz": guess}
    best = min(roots, key=lambda z: abs(z.real - guess) + 0.1 * abs(z.imag))
    leak = max(0.0, -2 * best.imag)
    cutoff = q * v[-1] / (2 * math.pi)
    return {"converged": True, "f_hz": float(best.real), "leak_fwhm_hz": leak, "guided": best.real < cutoff,
            "cladding_cutoff_hz": cutoff, "residual": float(abs(fun(best)))}
