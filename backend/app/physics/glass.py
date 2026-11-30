"""Composition -> elastic/optical/loss properties of doped silica glass.

This is the material model the dataset is built on. Every coefficient that is
uncertain in the literature lives in a parameter file
(calibration/glass_params.json) so it can be *fitted* to fibre measurements
instead of hard-coded.

Composition is given in wt% of each oxide (or F) in silica. Properties are
linear-additive in concentration (the "additivity model" used by Jen et al.
1986, Koyamada et al. 2004, Dragic & Ballato):

    X(c) = X_silica * (1 + sum_d k_X[d] * c_d)

Base silica:
    n(lambda)   Sellmeier, Malitson (1965) fused silica
    rho         2203 kg/m^3
    V_L, V_S    sqrt(c11/rho), sqrt(c44/rho) with c11 = 78 GPa, c44 = 31 GPa (Laude 2013)
    p11,p12,p44 0.12, 0.270, -0.073                                      (Laude 2013)
    eta11,12,44 1.6e-3, 1.29e-3, 0.16e-3 Pa s                            (Laude 2013)
                -> ~17 MHz bulk linewidth near 11 GHz (Dragic & Ballato 2018)

Default dopant coefficients (relative change per wt%) are Jen, Safaai-Jazi &
Farnell, IEEE TUFFC 33, 634 (1986) for n, V_L, V_S; density, photoelastic and
viscosity changes default to 0 and are calibration parameters.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DOPANTS = ("GeO2", "F", "Al2O3", "P2O5", "B2O3", "TiO2")

DEFAULT_PARAMS: dict[str, Any] = {
    "version": "jen1986-defaults",
    "silica": {"rho": 2203.0, "c11": 78e9, "c44": 31e9, "p11": 0.12, "p12": 0.270, "p44": -0.073,
               "eta11": 1.6e-3, "eta12": 1.29e-3, "eta44": 0.16e-3},
    # relative change per wt% of dopant
    "k_n": {"GeO2": 0.056e-2, "F": -0.31e-2, "Al2O3": 0.0888e-2, "P2O5": 0.0267e-2, "B2O3": -0.033e-2, "TiO2": 0.23e-2},
    "k_VL": {"GeO2": -0.47e-2, "F": -3.6e-2, "Al2O3": 0.179e-2, "P2O5": -0.410e-2, "B2O3": -1.23e-2, "TiO2": -0.59e-2},
    "k_VS": {"GeO2": -0.49e-2, "F": -3.1e-2, "Al2O3": 0.0895e-2, "P2O5": -0.543e-2, "B2O3": -1.18e-2, "TiO2": -0.45e-2},
    # density: Koyamada et al. JLT 22, 631 (2004) via Dragic & Ballato 2018 Eq. 14 (per wt%)
    "k_rho": {**{d: 0.0 for d in DOPANTS}, "GeO2": 0.64e-2, "F": -0.34e-2},
    "k_p12": {d: 0.0 for d in DOPANTS},
    # viscous linewidth: GeO2 fitted (Nikles); Al2O3, P2O5 from bulk end-members, linear in mol fraction:
    #   SiO2 17 MHz, P2O5 176.8 MHz (Dragic & Ballato 2018 Table 3), Al2O3-derived 274 MHz
    #   (Ballato & Dragic, Materials 7, 4411 (2014) Table 1), all at ~11 GHz -> +9.4 %/mol% P2O5 = 4.03 %/wt%,
    #   +15.1 %/mol% Al2O3 = 8.97 %/wt%. P2O5 then refitted to the measured 34 MHz of Tsvetkov et al. 2023's
    #   2.2 mol% P2O5 control fibre (end-member mixing gave 26 MHz): 11.07 %/wt% (25.8 %/mol%).
    "k_eta": {**{d: 0.0 for d in DOPANTS}, "P2O5": 11.07e-2, "Al2O3": 8.97e-2},
    "sources": {
        "k_n/k_VL/k_VS": "Jen, Safaai-Jazi, Farnell, IEEE TUFFC 33, 634 (1986), via Dragic & Ballato, Appl. Sci. 8, 1996 (2018) Table 2",
        "Al2O3/P2O5 k_n,k_VL": "Tsvetkov et al., Photonics 10, 1150 (2023) Table 1 (R_op and Kf at 1.55 um, per mol%; converted to wt%); k_VS keeps Jen's VS/VL ratio",
        "silica": "Laude et al. 2013 (NumBAT SiO2_2013_Laude); Malitson 1965 Sellmeier",
    },
}

PARAMS_FILE = Path(__file__).resolve().parents[3] / "calibration" / "glass_params.json"


def load_params(path: Path | None = None) -> dict[str, Any]:
    path = path or PARAMS_FILE
    if path.exists():
        params = json.loads(path.read_text())
        merged = json.loads(json.dumps(DEFAULT_PARAMS))
        for key, value in params.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key].update(value)
            else:
                merged[key] = value
        return merged
    return json.loads(json.dumps(DEFAULT_PARAMS))


def silica_index(wavelength_nm: float) -> float:
    """Malitson (1965) Sellmeier for fused silica."""
    lam = wavelength_nm * 1e-3
    b = (0.6961663, 0.4079426, 0.8974794)
    c = (0.0684043, 0.1162414, 9.896161)
    n2 = 1 + sum(bi * lam**2 / (lam**2 - ci**2) for bi, ci in zip(b, c))
    return math.sqrt(n2)


@dataclass
class Glass:
    composition: dict[str, float] = field(default_factory=dict)  # wt%

    def properties(self, wavelength_nm: float, params: dict[str, Any] | None = None) -> dict[str, float]:
        p = params or load_params()
        s = p["silica"]
        c = {d: float(self.composition.get(d, 0.0)) for d in DOPANTS}

        def factor(table: str) -> float:
            return 1.0 + sum(p[table].get(d, 0.0) * c[d] for d in DOPANTS)

        n = silica_index(wavelength_nm) * factor("k_n")
        rho = s["rho"] * factor("k_rho")
        vl = math.sqrt(s["c11"] / s["rho"]) * factor("k_VL")
        vs = math.sqrt(s["c44"] / s["rho"]) * factor("k_VS")
        c11 = rho * vl**2
        c44 = rho * vs**2
        c12 = c11 - 2 * c44
        p12 = s["p12"] * factor("k_p12")
        eta_f = factor("k_eta")
        return {
            "n": n, "rho": rho, "v_l": vl, "v_s": vs, "c11": c11, "c12": c12, "c44": c44,
            "p11": s["p11"], "p12": p12, "p44": s["p44"],
            "eta11": s["eta11"] * eta_f, "eta12": s["eta12"] * eta_f, "eta44": s["eta44"] * eta_f,
        }

    def numbat_material(self, name: str, wavelength_nm: float, params: dict[str, Any] | None = None) -> dict[str, Any]:
        q = self.properties(wavelength_nm, params)
        label = " + ".join(f"{v:g} wt% {d}" for d, v in sorted(self.composition.items()) if v) or "pure silica"
        return {
            "material_name": name,
            "format": "NumBATMaterial-fmt-2.0",
            "chemical": f"SiO2: {label}",
            "author": "NumBAT Studio glass model",
            "date": "generated",
            "institution": "Local workspace",
            "doi": "see backend/app/physics/glass.py",
            "comment": f"Glass model {(params or load_params()).get('version')} at {wavelength_nm} nm",
            "Re_n": round(q["n"], 7), "Im_n": 0.0, "s": round(q["rho"], 3),
            "crystal_class": "Isotropic", "crystal_sym": "no sym",
            "c_11": q["c11"], "c_12": q["c12"], "c_44": q["c44"],
            "p_11": q["p11"], "p_12": q["p12"], "p_44": q["p44"],
            "eta_11": q["eta11"], "eta_12": q["eta12"], "eta_44": q["eta44"],
        }
