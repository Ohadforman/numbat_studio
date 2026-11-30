"""Calibrate the glass model against Nikles et al. (JLT 1997) GeO2-core fibres.

Probe batch: Ge = 1, 3, 6, 10, 17.65 at two trial values of k_VL(GeO2), with
viscous (material) acoustic loss. Fit four parameters, each pinned by one
measured number:
    silica V_L scale  <- BFS of the 3 % fibre (12.8138 GHz at 1320 nm)
    k_VL(GeO2)        <- dBFS/dGe = -94 MHz per unit
    silica eta scale  <- FWHM of the 3 % fibre (35.8 MHz)
    k_eta(GeO2)       <- dFWHM/dGe = +1.4 MHz per unit
Then verify with the fitted parameters and write calibration/glass_params.json.

UNITS (v3): Nikles' concentrations are treated as mol% GeO2 and converted to
wt% for the glass model. Reasons: the "3 %" standard telecom fibre needs
~3.5 mol% to reach NA ~0.12; Deroh et al. (2019) measure SMF-28 (3.6 mol%)
at 10.845 GHz @1550 nm, which the mol% reading reproduces and the wt% reading
misses by 200 MHz; Tsvetkov et al. (2023, -87 MHz/mol%) and Shibata et al.
(1989, -107 MHz/mol%) agree with the mol% reading.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import ensure_workspace  # noqa: E402
from app.numbat_adapter.adapter import install_studio_materials  # noqa: E402
from app.persistence.file_store import FileStore  # noqa: E402
from app.physics.glass import DEFAULT_PARAMS, PARAMS_FILE, Glass  # noqa: E402
from app.schemas.lab import LabCreateRequest  # noqa: E402
from app.services.export_service import ExportService  # noqa: E402
from app.services.lab_service import LabService  # noqa: E402
from app.services.profile_service import PROFILE_MATERIALS_DIR  # noqa: E402
from app.services.project_service import ProjectService  # noqa: E402
from app.services.run_service import RunService  # noqa: E402

BENCH = json.loads((ROOT / "calibration" / "benchmarks.json").read_text())
WL = 1320.0
CORE_R = 4.5
GE = [1.0, 3.0, 6.0, 10.0, 17.65]  # mol% GeO2 (see UNITS)
M_GEO2, M_SIO2 = 104.64, 60.08


def mol_to_wt(mol: float) -> float:
    x = mol / 100
    return 100 * x * M_GEO2 / (x * M_GEO2 + (1 - x) * M_SIO2)
TARGET = {"bfs3": 12.8138, "slope": -0.094, "fwhm3": 35.8, "fwhm_slope": 1.4}
OUT = ROOT / "calibration" / "results"
SIM = {"project_name": "calibration nikles1997", "wavelength_nm": WL, "em_modes": 20, "acoustic_modes": 60,
       "pump_mode": 0, "stokes_mode": 0, "advanced": {"solve_cladding_radius_um": 5 * CORE_R, "fixed_q": None}}
WORKERS = int(sys.argv[1]) if len(sys.argv) > 1 else 4


def say(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def clone(p: dict) -> dict:
    return json.loads(json.dumps(p))


def write_material(name: str, comp: dict, params: dict) -> None:
    PROFILE_MATERIALS_DIR.mkdir(parents=True, exist_ok=True)
    (PROFILE_MATERIALS_DIR / f"{name}.json").write_text(json.dumps(Glass(comp).numbat_material(name, WL, params), indent=2))


def geometry(core: str, clad: str) -> dict:
    return {"name": "Nikles step fibre", "type": "concentric_circular_fiber", "layers": [
        {"id": "core", "name": "Core", "material_id": core, "radius_um": CORE_R, "color": "#f97316", "visible": True},
        {"id": "cladding", "name": "Cladding", "material_id": clad, "radius_um": 62.5, "color": "#6058ff", "visible": True}]}


def run_batch(tag: str, params: dict, labs: LabService, runs: RunService) -> list[dict]:
    clad = f"cal_{tag}_clad"
    write_material(clad, {}, params)
    cores = []
    for ge in GE:
        name = f"cal_{tag}_ge{ge:05.2f}".replace(".", "p")
        write_material(name, {"GeO2": mol_to_wt(ge)}, params)
        cores.append(name)
    install_studio_materials()
    lab = labs.create_lab(LabCreateRequest(name=f"calibration {tag}", geometry=geometry(cores[0], clad), simulation=SIM, max_workers=WORKERS,
                                           sweeps=[{"parameter": "layer:core:material", "values": cores}]))
    while labs.get_lab(lab.id).status in ("queued", "running", "cancelling"):
        time.sleep(5)
    out = []
    for rid in labs.get_lab(lab.id).run_ids:
        run = runs.get_run(rid)
        core = run.geometry.layers[0].material_id
        ge = GE[cores.index(core)]
        s = run.summary
        out.append({"ge": ge, "ge_wt": mol_to_wt(ge), "status": run.status, "error": run.error, "run_id": rid,
                    "bfs_ghz": s.get("spectrum_peak_frequency_ghz"), "fwhm_mhz": s.get("spectrum_fwhm_mhz"),
                    "peak_gain": s.get("spectrum_peak_gain"), "n_eff": s.get("pump_n_eff")})
        say(f"  {tag} Ge={ge}: {run.status} BFS={out[-1]['bfs_ghz']} FWHM={out[-1]['fwhm_mhz']} gain={out[-1]['peak_gain']} err={run.error}")
    return sorted(out, key=lambda r: r["ge"])


def linear(rows: list[dict], key: str) -> tuple[float, float]:
    ok = [r for r in rows if r["status"] == "done" and r[key] is not None]
    x = np.array([r["ge"] for r in ok]); y = np.array([r[key] for r in ok])
    slope, intercept = np.polyfit(x, y, 1)
    return float(slope), float(intercept)


def main() -> None:
    ensure_workspace()
    OUT.mkdir(parents=True, exist_ok=True)
    store = FileStore()
    runs = RunService(store, ExportService(), ProjectService(store))
    labs = LabService(store, runs)
    say(f"NumBAT: {runs.adapter.status}")
    report = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "targets": TARGET}

    base = clone(DEFAULT_PARAMS)
    trial = clone(DEFAULT_PARAMS); trial["k_VL"]["GeO2"] = -0.75e-2
    say("Probe A: Jen k_VL(GeO2) = -0.47 %/unit")
    probe_a = run_batch("pa", base, labs, runs)
    say("Probe B: k_VL(GeO2) = -0.75 %/unit")
    probe_b = run_batch("pb", trial, labs, runs)
    report["probe_a"], report["probe_b"] = probe_a, probe_b

    # ---- fit ---------------------------------------------------------------
    sa, ia = linear(probe_a, "bfs_ghz"); sb, ib = linear(probe_b, "bfs_ghz")
    ka, kb = base["k_VL"]["GeO2"], trial["k_VL"]["GeO2"]
    k_fit = ka + (TARGET["slope"] - sa) * (kb - ka) / (sb - sa)          # slope is linear in k
    bfs3_at_k = (ia + 3 * sa) + ((ib + 3 * sb) - (ia + 3 * sa)) * (k_fit - ka) / (kb - ka)
    v_scale = TARGET["bfs3"] / bfs3_at_k                                   # BFS proportional to V
    fs, fi = linear(probe_a, "fwhm_mhz")
    fwhm3_sim = fi + 3 * fs
    # FWHM ~ eta (Q >> 1). Model: FWHM(c) = s * F_sim(c) * (1 + k_eta c), matched at c = 3 with slope.
    k_eta = TARGET["fwhm_slope"] / (TARGET["fwhm3"] - 3 * TARGET["fwhm_slope"]) / (mol_to_wt(3.0) / 3.0)  # per wt%
    eta_scale = (TARGET["fwhm3"] / (1 + mol_to_wt(3.0) * k_eta)) / (fwhm3_sim - 3 * fs) if (fwhm3_sim - 3 * fs) else 1.0
    fitted = clone(DEFAULT_PARAMS)
    fitted["version"] = "nikles1997-mol-v3a"
    fitted["k_VL"]["GeO2"] = k_fit
    fitted["k_VS"]["GeO2"] = DEFAULT_PARAMS["k_VS"]["GeO2"] * k_fit / DEFAULT_PARAMS["k_VL"]["GeO2"]
    fitted["silica"]["c11"] = DEFAULT_PARAMS["silica"]["c11"] * v_scale**2
    fitted["silica"]["c44"] = DEFAULT_PARAMS["silica"]["c44"] * v_scale**2
    for key in ("eta11", "eta12", "eta44"):
        fitted["silica"][key] = DEFAULT_PARAMS["silica"][key] * eta_scale
    fitted["k_eta"]["GeO2"] = k_eta
    fitted["fit"] = {"date": time.strftime("%Y-%m-%d"), "units": "Nikles GeO2 read as mol%", "benchmarks": ["nikles1997_standard_fibre", "nikles1997_ge_series_bfs_slope", "nikles1997_ge_series_fwhm_slope"],
                     "v_scale": v_scale, "eta_scale": eta_scale, "probe_slopes_ghz_per_unit": [sa, sb]}
    report["fit"] = fitted["fit"] | {"k_VL_GeO2": k_fit, "k_eta_GeO2": k_eta}
    say(f"Fit: k_VL(GeO2) = {k_fit*100:.3f} %/unit, silica V_L x{v_scale:.5f}, eta x{eta_scale:.3f}, k_eta(GeO2) = {k_eta*100:.2f} %/unit")

    say("Verify with fitted parameters")
    verify = run_batch("v1", fitted, labs, runs)
    vs, vi = linear(verify, "bfs_ghz"); ws, wi = linear(verify, "fwhm_mhz")
    report["verify"] = verify
    report["verify_metrics"] = {"bfs3_ghz": vi + 3 * vs, "bfs_slope_mhz": vs * 1e3, "fwhm3_mhz": wi + 3 * ws, "fwhm_slope_mhz": ws}
    say(f"Verified: BFS(3)={vi+3*vs:.4f} GHz (target 12.8138), slope {vs*1e3:.1f} MHz/unit (target -94), "
        f"FWHM(3)={wi+3*ws:.2f} MHz (target 35.8), slope {ws:.2f} MHz/unit (target 1.4)")
    PARAMS_FILE.write_text(json.dumps(fitted, indent=2))
    report["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    (OUT / "nikles1997_calibration.json").write_text(json.dumps(report, indent=2, default=str))
    say(f"Wrote {PARAMS_FILE} and {OUT / 'nikles1997_calibration.json'}")


if __name__ == "__main__":
    main()
