"""Validate the calibrated simulation against published measurements.

Each check names its paper, the measured number, the tolerance, and whether
the number was used for fitting (role "fit": must reproduce) or is held out
(role "held-out": a real test of predictive power). Writes
validation/results/validation_report.json and validation_report.md.
Run:  validation/Run validation.command   (Mac)  or  python validation/run_validation.py [workers]
"""
from __future__ import annotations

import json
import os
import math
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import ensure_workspace  # noqa: E402
from app.numbat_adapter.adapter import install_studio_materials  # noqa: E402
from app.persistence.file_store import FileStore  # noqa: E402
from app.physics.glass import Glass, load_params  # noqa: E402
from app.physics.scalar_modes import estimate  # noqa: E402
from app.physics.leaky_acoustic import leaky_mode  # noqa: E402
from app.schemas.lab import LabCreateRequest  # noqa: E402
from app.services.export_service import ExportService  # noqa: E402
from app.services.lab_service import LabService  # noqa: E402
from app.services.profile_service import PROFILE_MATERIALS_DIR  # noqa: E402
from app.services.project_service import ProjectService  # noqa: E402
from app.services.run_service import RunService  # noqa: E402

OUT = Path(os.environ["SBS_RESULTS_DIR"]) if os.environ.get("SBS_RESULTS_DIR") else ROOT / "validation" / "results"  # station: results_station
WORKERS = int(sys.argv[1]) if len(sys.argv) > 1 else 2
POL = 2 / 3  # random-polarisation factor applied to every measured (non-PM) fibre gain
P = load_params()
M_GEO2, M_SIO2 = 104.64, 60.08
MOLAR = {"GeO2": 104.64, "Al2O3": 101.96, "P2O5": 141.94, "B2O3": 69.62, "TiO2": 79.87}

SRC = {
    "nikles": "Nikles, Thevenaz, Robert, J. Lightwave Technol. 15, 1842 (1997)",
    "shibata": "Shibata, Okamoto, Azuma, J. Opt. Soc. Am. B 6, 1167 (1989), abstract",
    "dragic": "Dragic & Ballato, Appl. Sci. 8, 1996 (2018), Table 3",
    "ruffin": "Ruffin, Li, Chen, Kobyakov, Annunziata, Opt. Lett. 30, 3123 (2005), Table 1",
    "deroh19": "Deroh et al., heavily GeO2-doped fibres, 2019 (femto-st author manuscript), Table I",
    "deroh20": "Deroh et al., SBS at 2 um in IR glass fibres, OSA 2020 (femto-st author manuscript)",
    "tsvetkov": "Tsvetkov et al., Photonics 10, 1150 (2023)",
    "song": "Song, Jung, Oh, Sensors 19, 4731 (2019)",
    "kikuchi": "Kikuchi & Yamazaki, SMF-28 Ultra at 1064 nm, arXiv:2601.06569, Tables 3-4",
    "alasia": "Alasia et al., SPIE 5855 (2005), Table 3 (OFS AllWave, G.652.D, 295 K)",
    "kapa": "Kapa, Schreier, Krebber, Sensors 19, 1527 (2019), Sec. 2 (ultra-low-loss fibre)",
}


def say(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def mol_to_wt(mol: float, dopant: str = "GeO2") -> float:
    x, m = mol / 100, MOLAR[dopant]
    return 100 * x * m / (x * m + (1 - x) * M_SIO2)


mol_to_wt_geo2 = mol_to_wt


def ge_for_delta(delta: float, wl: float) -> float:
    """wt% GeO2 giving relative index difference delta = (n1 - n2) / n1 over silica."""
    n2 = Glass({}).properties(wl, P)["n"]
    lo, hi = 0.0, 40.0
    for _ in range(60):
        mid = (lo + hi) / 2
        n1 = Glass({"GeO2": mid}).properties(wl, P)["n"]
        lo, hi = (mid, hi) if (n1 - n2) / n1 < delta else (lo, mid)
    return (lo + hi) / 2


C0 = 299792458.0
THEORY = {
    "gloge": "Gloge, Appl. Opt. 10, 2252 (1971): exact LP01 of a weakly guiding step fibre",
    "visc": "viscous phonon damping Gamma = eta11 q^2 / rho (Auld, Acoustic Fields and Waves; Kobyakov et al., Adv. Opt. Photon. 2, 1 (2010))",
    "gain": "g_B = 2 pi n^7 p12^2 / (c lambda^2 rho V dnu) (Agrawal, Nonlinear Fiber Optics; Kobyakov 2010) x acousto-optic overlap / Aeff",
}


def lp01_neff(n1: float, n2: float, a_um: float, wl_nm: float) -> float:
    """Scalar LP01 effective index: u J1(u)/J0(u) = w K1(w)/K0(w), u^2 + w^2 = V^2."""
    from scipy.optimize import brentq
    from scipy.special import j0, j1, k0, k1
    v = 2 * math.pi * a_um / (wl_nm * 1e-3) * math.sqrt(n1**2 - n2**2)
    f = lambda u: u * j1(u) / j0(u) - math.sqrt(v * v - u * u) * k1(math.sqrt(v * v - u * u)) / k0(math.sqrt(v * v - u * u))
    u = brentq(f, 1e-6, min(v, 2.404825) - 1e-9)
    b = 1 - (u / v) ** 2
    return math.sqrt(n2**2 + b * (n1**2 - n2**2))


def theory_checks(checks: list, tag: str, core: dict, clad: dict, a: float, wl: float, res: dict) -> None:
    """Compare a step-index NumBAT run with closed-form theory."""
    if res.get("n_eff") is None or res.get("fwhm_mhz") is None or res.get("peak_gain") is None:
        return
    gc, gl = Glass(core).properties(wl, P), Glass(clad).properties(wl, P)
    n_th = lp01_neff(gc["n"], gl["n"], a, wl)
    check(checks, f"theory_neff_{tag}", "theory", THEORY["gloge"], f"{tag}: LP01 n_eff", round(n_th, 6), res["n_eff"], 1.5e-4, False,
          "NumBAT is full-vector; the scalar solution differs by O(delta^2)")
    q = 4 * math.pi * res["n_eff"] / (wl * 1e-9)
    dnu = gc["eta11"] * q * q / gc["rho"] / (2 * math.pi) / 1e6
    check(checks, f"theory_fwhm_{tag}", "theory", THEORY["visc"], f"{tag}: core-mode linewidth (MHz)", round(dnu, 2), res["fwhm_mhz"], 0.15, True,
          "closed form assumes all acoustic energy in the core glass; waveguide spreading lowers it slightly")
    sc = scalar(core, clad, a, wl)
    lm = leaky_mode([a], [gc["v_l"], gl["v_l"]], wl, sc["n_eff"], guess_hz=sc["bfs_hz"])
    check(checks, f"theory_leaky_vs_fd_{tag}", "theory", "transfer-matrix + outgoing-wave root (leaky_acoustic.py) vs finite-difference eigen (scalar_modes.py)",
          f"{tag}: guided L01 BFS, two independent 1-D solvers (GHz)", round(sc["bfs_hz"] * 1e-9, 6),
          round(lm["f_hz"] * 1e-9, 6) if lm.get("converged") else None, 1e-4, False, "guided core: leakage must be 0" if lm.get("leak_fwhm_hz", 1) == 0 else "LEAK > 0 for a guided core")
    gb = 2 * math.pi * gc["n"] ** 7 * gc["p12"] ** 2 / (C0 * (wl * 1e-9) ** 2 * gc["rho"] * gc["v_l"] * res["fwhm_mhz"] * 1e6)
    g_th = gb * sc["ao_overlap"] / (sc["aeff_um2"] * 1e-12)
    check(checks, f"theory_gain_{tag}", "theory", THEORY["gain"], f"{tag}: peak gain (1/(W m))", round(g_th, 4), round(res["peak_gain"], 4), 0.12, True,
          f"g_B = {gb:.3e} m/W, overlap {sc['ao_overlap']:.3f}, Aeff {sc['aeff_um2']:.1f} um2 (scalar)")


def bulk_bfs_ghz(comp: dict, wl: float) -> float:
    q = Glass(comp).properties(wl, P)
    return 2 * q["n"] * q["v_l"] / (wl * 1e-9) * 1e-9


def material(name: str, comp: dict, wl: float) -> str:
    PROFILE_MATERIALS_DIR.mkdir(parents=True, exist_ok=True)
    (PROFILE_MATERIALS_DIR / f"{name}.json").write_text(json.dumps(Glass(comp).numbat_material(name, wl, P), indent=2))
    return name


def scalar(core: dict, clad: dict, a: float, wl: float, r_out: float = 40.0) -> dict:
    g, c = Glass(core).properties(wl, P), Glass(clad).properties(wl, P)
    return estimate([a, r_out], [g["n"], c["n"]], [g["v_l"], c["v_l"]], [g["rho"], c["rho"]], wl, points=2000)


def dehyb_info(path: str | None):
    try:
        r = json.loads(Path(path).read_text())
        r = r.get("result", r)
        return r["acoustic_scan"]["summed_spectrum"].get("dehybridized")
    except Exception:  # noqa: BLE001
        return None


class Runner:
    def __init__(self) -> None:
        ensure_workspace()
        store = FileStore()
        self.runs = RunService(store, ExportService(), ProjectService(store))
        self.labs = LabService(store, self.runs)
        say(f"NumBAT: {self.runs.adapter.status}")

    def batch(self, tag: str, wl: float, a: float, clad: str, cores: list[str], solve_r: float, em_modes: int = 20) -> dict[str, dict]:
        install_studio_materials()
        sim = {"project_name": f"validation {tag}", "wavelength_nm": wl, "em_modes": em_modes, "acoustic_modes": 60,
               "pump_mode": 0, "stokes_mode": 0, "advanced": {"solve_cladding_radius_um": solve_r, "fixed_q": None}}
        geo = {"name": tag, "type": "concentric_circular_fiber", "layers": [
            {"id": "core", "name": "Core", "material_id": cores[0], "radius_um": a, "color": "#f97316", "visible": True},
            {"id": "cladding", "name": "Cladding", "material_id": clad, "radius_um": 62.5, "color": "#6058ff", "visible": True}]}
        lab = self.labs.create_lab(LabCreateRequest(name=f"validation {tag}", geometry=geo, simulation=sim, max_workers=WORKERS,
                                                    sweeps=[{"parameter": "layer:core:material", "values": cores}]))
        while self.labs.get_lab(lab.id).status in ("queued", "running", "cancelling"):
            time.sleep(5)
        out = {}
        for rid in self.labs.get_lab(lab.id).run_ids:
            run = self.runs.get_run(rid)
            s = run.summary or {}
            row = {"status": run.status, "error": run.error, "run_id": rid, "bfs_ghz": s.get("spectrum_peak_frequency_ghz"),
                   "fwhm_mhz": s.get("spectrum_fwhm_mhz"), "peak_gain": s.get("spectrum_peak_gain"), "n_eff": s.get("pump_n_eff"),
                   "dehybridized": dehyb_info(run.result_path)}
            out[run.geometry.layers[0].material_id] = row
            say(f"  {tag} {run.geometry.layers[0].material_id}: {row}")
        return out


def check(checks: list, cid: str, role: str, source: str, quantity: str, measured, simulated, tol: float, rel: bool, note: str = "") -> None:
    if simulated is None or measured is None:
        status, err = "ERROR", None
    else:
        err = (simulated - measured) / abs(measured) if rel else simulated - measured
        status = "PASS" if abs(err) <= tol else "FAIL"
    checks.append({"id": cid, "role": role, "source": source, "quantity": quantity, "measured": measured, "simulated": simulated,
                   "error": err, "tolerance": tol, "relative": rel, "status": status, "note": note})
    say(f"{status:5s} {cid}: {quantity} measured {measured} simulated {simulated}")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []
    t0 = time.time()

    # ---- analytic (no FEM): bulk silica, Dragic & Ballato 2018 ----------------------
    s = P["silica"]; v = math.sqrt(s["c11"] / s["rho"]); q = 2 * math.pi * 11e9 / v
    check(checks, "bulk_silica_VL", "held-out", SRC["dragic"], "bulk silica V_L (m/s)", 5970, round(v, 1), 0.005, True)
    check(checks, "bulk_silica_fwhm", "held-out", SRC["dragic"], "bulk silica Brillouin FWHM at 11 GHz (MHz)", 17.0,
          round(s["eta11"] * q * q / s["rho"] / 2 / math.pi / 1e6, 2), 0.20, True,
          "viscosity is fitted to Nikles' fibres, whose own 0 % extrapolation (31.6 MHz @13.1 GHz) scales to ~22 MHz at 11 GHz: tension between papers")

    r = Runner()
    silica13 = material("val_clad_si_1320", {}, 1320)
    silica15 = material("val_clad_si_1550", {}, 1550)

    # ---- Nikles 1997 standard fibre (fit target: must reproduce) ---------------------
    std13 = material("val_ge3mol_1320", {"GeO2": mol_to_wt(3.0)}, 1320)  # Nikles "3 %" read as mol% (calibration v3)
    res = r.batch("nikles_std", 1320, 4.5, silica13, [std13], 22.5)[std13]
    check(checks, "nikles_std_bfs", "fit", SRC["nikles"] + " Sec. III", "BFS 3 mol% GeO2, 9 um core, 1320 nm (GHz)", 12.8138, res["bfs_ghz"], 0.005, False)
    check(checks, "nikles_std_fwhm", "fit", SRC["nikles"] + " Sec. III", "FWHM same fibre (MHz)", 35.8, res["fwhm_mhz"], 0.10, True)
    std_1320 = res
    theory_checks(checks, "nikles_std_1320", {"GeO2": mol_to_wt(3.0)}, {}, 4.5, 1320, res)

    # ---- Nikles: pure-silica-core fibre (F-doped cladding) -----------------------
    pscf_clad = material("val_clad_f1_1320", {"F": 1.0}, 1320)
    core_si = material("val_core_si_1320", {}, 1320)
    res = r.batch("nikles_pscf", 1320, 4.5, pscf_clad, [core_si], 30.0)[core_si]
    bulk_bfs = 12.8138 + 3 * 0.094  # Nikles: PSCF agrees with the extrapolated 0 wt% value
    check(checks, "nikles_pscf_bfs", "held-out", SRC["nikles"] + " Sec. V", "BFS pure-silica core / F cladding, 1320 nm (GHz)", round(bulk_bfs, 4),
          res["bfs_ghz"], 0.03, False, "measured value = Ge-series extrapolation to 0 wt% (paper: excellent agreement)")
    trend0 = 35.8 - 3 * 1.4
    # anti-guided core: material + radiation leakage (outgoing-wave leaky mode), as in dataset/runner.py
    gsi, gf = Glass({}).properties(1320, P), Glass({"F": 1.0}).properties(1320, P)
    lm = leaky_mode([4.5], [gsi["v_l"], gf["v_l"]], 1320, res["n_eff"], guess_hz=res["bfs_ghz"] * 1e9) if res.get("n_eff") else {}
    qn = 4 * math.pi * (res.get("n_eff") or 1.444) / 1320e-9
    total = gsi["eta11"] * qn * qn / gsi["rho"] / (2 * math.pi) / 1e6 + (lm.get("leak_fwhm_hz", 0) / 1e6 if lm.get("converged") else 0)
    check(checks, "nikles_pscf_broader", "held-out", SRC["nikles"] + " Sec. V", "PSCF linewidth broader than Ge trend at 0 wt% (1 = yes)", 1.0,
          1.0 if total > trend0 else 0.0, 0.0, False,
          f"material + leakage = {total:.1f} MHz (leak {lm.get('leak_fwhm_hz', 0) / 1e6:.2f} MHz) vs Ge trend {trend0:.1f} MHz; raw FEM {res['fwhm_mhz']} MHz")

    # ---- Wavelength scaling of the standard fibre (physics consistency) ----------
    std15 = material("val_ge3mol_1550", {"GeO2": mol_to_wt(3.0)}, 1550)
    mols = [2.0, 4.0, 6.0]
    ge15 = [material(f"val_ge{m:.0f}mol_1550", {"GeO2": mol_to_wt_geo2(m)}, 1550) for m in mols]
    res15 = r.batch("ge_1550", 1550, 4.5, silica15, [std15] + ge15, 22.5)
    s15 = res15[std15]
    if s15["bfs_ghz"] and std_1320["bfs_ghz"] and s15["n_eff"] and std_1320["n_eff"]:
        expect = std_1320["bfs_ghz"] * (1320 / 1550) * (s15["n_eff"] / std_1320["n_eff"])
        check(checks, "scaling_bfs", "physics", "BFS = 2 n_eff V / lambda", "BFS at 1550 vs scaled from 1320 (GHz)", round(expect, 4), s15["bfs_ghz"], 0.01, False)
    if s15["fwhm_mhz"] and std_1320["fwhm_mhz"] and s15["bfs_ghz"]:
        expect = std_1320["fwhm_mhz"] * (s15["bfs_ghz"] / std_1320["bfs_ghz"]) ** 2
        check(checks, "scaling_fwhm", "physics", "viscous loss: FWHM ~ nu_B^2", "FWHM at 1550 vs nu^2 scaling (MHz)", round(expect, 2), s15["fwhm_mhz"], 0.10, True)

    for m, n in zip(mols, ge15):
        theory_checks(checks, f"ge{m:.0f}mol_1550", {"GeO2": mol_to_wt(m)}, {}, 4.5, 1550, res15[n])

    # ---- Shibata 1989: BFS slope per mol% GeO2 at 1550 nm (held out) --------------
    pts = [(m, res15[n]["bfs_ghz"]) for m, n in zip(mols, ge15) if res15[n]["bfs_ghz"]]
    slope = float(np.polyfit([p[0] for p in pts], [p[1] for p in pts], 1)[0]) * 1e3 if len(pts) >= 2 else None
    check(checks, "shibata_ge_slope", "held-out", SRC["shibata"], "dBFS/dGeO2 at 1550 nm (MHz per mol%)", -107.0,
          None if slope is None else round(slope, 1), 0.15, True, "papers disagree: Nikles -94/mol% @1320 (= -80 @1550), Tsvetkov -87, Shibata -107")

    # ---- Ruffin 2005: step SMF with Aeff 83.7 um2 ---------------------------------
    lo, hi = 3.0, 9.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if scalar({"GeO2": mid}, {}, 4.1, 1550)["aeff_um2"] > 83.7:
            lo = mid
        else:
            hi = mid
    ge_ruffin = (lo + hi) / 2
    sc = scalar({"GeO2": ge_ruffin}, {}, 4.1, 1550)
    check(checks, "ruffin_overlap", "held-out", SRC["ruffin"], "acousto-optic overlap of step SMF (Aeff 83.7 um2)", 0.964, round(sc["ao_overlap"], 4), 0.03, True,
          f"design: 4.1 um core, {ge_ruffin:.2f} wt% GeO2 (chosen to give Aeff 83.7 um2; scalar model)")
    smf = material("val_smf_ruffin_1550", {"GeO2": ge_ruffin}, 1550)
    res = r.batch("ruffin_smf", 1550, 4.1, silica15, [smf], 22.0)[smf]
    alpha = 0.2 / (10 * math.log10(math.e)) / 1e3  # 0.2 dB/km -> 1/m (assumed; not given in the paper abstract)
    meas = round(4461.95 * alpha, 4)
    sim = None if res["peak_gain"] is None else round(res["peak_gain"] * POL, 4)
    check(checks, "ruffin_gain", "held-out", SRC["ruffin"], "g_B/Aeff of step SMF, random polarisation (1/(W m))", meas, sim, 0.25, True,
          "from gB/(alpha Aeff) = 4461.95 /W with ASSUMED alpha = 0.2 dB/km; simulated co-polarised gain x 2/3")

    # ---- Tsvetkov 2023 Table 1: BFS change per mol% at 1550 nm (bulk, analytic) ------
    for dop, kf in (("GeO2", -87.0), ("Al2O3", 50.0), ("P2O5", -99.0)):
        sim = (bulk_bfs_ghz({dop: mol_to_wt(1.0, dop)}, 1550) - bulk_bfs_ghz({}, 1550)) * 1e3
        check(checks, f"tsvetkov_kf_{dop}", "source" if dop != "GeO2" else "cross-check", SRC["tsvetkov"] + " Table 1",
              f"bulk dBFS/d[{dop}] at 1550 nm (MHz per mol%)", kf, round(sim, 1), 0.20, True,
              "Al2O3/P2O5 coefficients are TAKEN from this table (role 'source'); GeO2 is fitted to Nikles, so it is an independent cross-check")
    check(checks, "tsvetkov_silica_bfs", "cross-check", SRC["tsvetkov"] + " Sec. 2.3", "pure silica BFS at 1550 nm (GHz)", 11.08,
          round(bulk_bfs_ghz({}, 1550), 4), 0.01, True, "model value quoted by the paper (V = 5944 m/s), not a measurement")

    # ---- Deroh 2019/2020: SMF-28 (3.6 mol% GeO2, 8.2 um core) at 1550 and ~2000 nm --------
    smf_wt = mol_to_wt(3.6)
    sc = scalar({"GeO2": smf_wt}, {}, 4.1, 1550)
    check(checks, "deroh_smf28_aeff", "held-out", SRC["deroh19"], "SMF-28 Aeff at 1550 nm (um2)", 78.3, round(sc["aeff_um2"], 1), 0.05, True, "scalar LP01 model")
    for wl, bfs, fw, gb, src in ((1550, 10.845, 28.0, 0.23, SRC["deroh19"]), (2000, 8.40, 15.0, 0.25, SRC["deroh20"])):
        mat = material(f"val_smf28_{wl}", {"GeO2": smf_wt}, wl)
        clad = material(f"val_clad_si_{wl}b", {}, wl)
        res = r.batch(f"deroh_smf28_{wl}", wl, 4.1, clad, [mat], 22.0)[mat]
        theory_checks(checks, f"smf28_{wl}", {"GeO2": smf_wt}, {}, 4.1, wl, res)
        check(checks, f"deroh_smf28_bfs_{wl}", "held-out", src, f"SMF-28 BFS at {wl} nm (GHz)", bfs, res["bfs_ghz"], 0.03 if wl == 1550 else 0.06, False,
              "" if wl == 1550 else "paper gives the wavelength only as ~2 um; 1 % in wavelength = 84 MHz")
        check(checks, f"deroh_smf28_fwhm_{wl}", "held-out", src, f"SMF-28 linewidth at {wl} nm (MHz)", fw, res["fwhm_mhz"], 0.15, True)
        check(checks, f"deroh_smf28_gain_{wl}", "held-out", src, f"SMF-28 gB/Aeff at {wl} nm (1/(W m)), random polarisation", gb,
              None if res["peak_gain"] is None else round(res["peak_gain"] * POL, 4), 0.25, True,
              "measured value = 21/(P_th L) (threshold rule); simulated co-polarised gain x 2/3 (random polarisation)"
              + ("; NOTE the paper's ~2 um wavelength is approximate and its gain rises vs 1550 nm although Aeff grows" if wl == 2000 else ""))

    # ---- Deroh 2019: HNLF with 21 mol% GeO2 (outside the dataset range: stretch test) ------
    hn = material("val_hnlf21_1550", {"GeO2": mol_to_wt(21.0)}, 1550)
    res = r.batch("deroh_hnlf21", 1550, 2.5, silica15, [hn], 15.0)[hn]
    check(checks, "deroh_hnlf21_bfs", "stretch", SRC["deroh19"], "HNLF 21 mol% GeO2, 5 um core: BFS (GHz)", 9.648, res["bfs_ghz"], 0.10, False,
          "21 mol% = 32 wt% is beyond the dataset limit (20 wt%) and the linear dopant model")
    check(checks, "deroh_hnlf21_fwhm", "stretch", SRC["deroh19"], "HNLF 21 mol% GeO2: linewidth (MHz)", 55.0, res["fwhm_mhz"], 0.25, True)

    # ---- Song 2019: Corning HI1060 family at 1064 nm (BFS only: FWHM measured above threshold) ----
    clad10 = material("val_clad_si_1064", {}, 1064)
    for name, delta, d, bfs in (("hi1060", 0.0048, 5.3, 15.76), ("hi1060flex", 0.010, 3.4, 15.17)):
        mat = material(f"val_{name}_1064", {"GeO2": ge_for_delta(delta, 1064)}, 1064)
        res = r.batch(name, 1064, d / 2, clad10, [mat], max(15.0, 5 * d / 2))[mat]
        check(checks, f"song_{name}_bfs", "held-out*", SRC["song"], f"{name} (delta {delta*100:.2f}%, {d} um core) BFS at 1064 nm (GHz)", bfs, res["bfs_ghz"], 0.08, False,
              "* composition proprietary: GeO2-only core inferred from the specified index difference; a co-doped/F-trench design shifts the BFS")

    # ---- Kikuchi & Yamazaki: SMF-28 Ultra at 1064 nm (index contrast and core from Table 3) ----
    wl = 1064
    d_k = (1.4730 - 1.4677) / 1.4730
    ge_k = ge_for_delta(d_k, wl)
    clad_k = material("val_clad_si_1064k", {}, wl)
    core_k = material("val_smf28u_1064", {"GeO2": ge_k}, wl)
    res = r.batch("kikuchi_smf28u", wl, 4.2, clad_k, [core_k], 20.0)[core_k]
    check(checks, "kikuchi_smf28u_bfs", "held-out", SRC["kikuchi"], "SMF-28 Ultra L01 BFS at 1064 nm (GHz)", 15.790, res["bfs_ghz"], 0.03, False,
          f"GeO2 {ge_k:.2f} wt% from the paper's core/cladding index (delta {d_k*100:.3f} %), a = 4.2 um")
    check(checks, "kikuchi_smf28u_fwhm", "ambiguous", SRC["kikuchi"], "SMF-28 Ultra L01 linewidth at 1064 nm (MHz)", 30.0, res["fwhm_mhz"], 0.15, True,
          "paper reports Gamma/2pi from a model fit; FWHM = Gamma/2pi or 2 Gamma/2pi depending on convention (2x -> 60 MHz); not counted")
    check(checks, "kikuchi_smf28u_gain", "ambiguous", SRC["kikuchi"], "SMF-28 Ultra L01 gB/Aeff at 1064 nm (1/(W m)), random pol.", 0.160,
          None if res["peak_gain"] is None else round(res["peak_gain"] * POL, 4), 0.30, True,
          "fitted 160 /(W km) vs the paper's own theory 258; normalised-mode G_B definition, no Aeff; not counted")
    theory_checks(checks, "smf28u_1064", {"GeO2": ge_k}, {}, 4.2, wl, res)

    # ---- AllWave (G.652.D) and an ultra-low-loss fibre at 1550 nm: classes with assumed designs ----
    res_aw = r.batch("alasia_allwave", 1550, 4.1, silica15, [material("val_allwave_1550", {"GeO2": mol_to_wt(3.6)}, 1550)], 22.0)["val_allwave_1550"]
    check(checks, "alasia_allwave_bfs", "held-out*", SRC["alasia"], "OFS AllWave BFS at 1550 nm (GHz)", 10.8413, res_aw["bfs_ghz"], 0.04, False,
          "* design assumed = SMF-28 class (3.6 mol% GeO2, 8.2 um core)")
    clad_f = material("val_clad_f_ull", {"F": 0.30 * 1.444 / 100 / (1.444 * 0.0031)}, 1550)
    core_si = material("val_core_si_ull", {}, 1550)
    res_u = r.batch("kapa_ull", 1550, 5.5, clad_f, [core_si], 25.0)[core_si]
    check(checks, "kapa_ull_bfs", "held-out*", SRC["kapa"], "ultra-low-loss pure-silica-core fibre BFS at 1550 nm (GHz)", 11.030, res_u["bfs_ghz"], 0.06, False,
          "* design assumed (G.654: pure silica core, F cladding -0.30 %, a = 5.5 um); temperature and core chlorine unknown")

    # ---- Tsvetkov 2023 control fibre: uniform 2.2 mol% P2O5, 20 um core, 1555 nm ---------
    clad1555 = material("val_clad_si_1555", {}, 1555)
    pcore = material("val_p2o5_1555", {"P2O5": mol_to_wt(2.2, "P2O5")}, 1555)
    res = r.batch("tsvetkov_control", 1555, 10.0, clad1555, [pcore], 30.0, em_modes=30)[pcore]
    check(checks, "tsvetkov_control_fwhm", "fit", SRC["tsvetkov"] + " Table 3", "2.2 mol% P2O5 LMA fibre linewidth (MHz)", 34.0, res["fwhm_mhz"], 0.20, True,
          "k_eta(P2O5) is fitted to this fibre (end-member mixing alone gave 26 MHz)")
    gb = None if res["peak_gain"] is None else round(res["peak_gain"] * POL * 325e-12 * 1e12, 2)
    check(checks, "tsvetkov_control_gb", "held-out", SRC["tsvetkov"] + " Table 3", "2.2 mol% P2O5 LMA fibre gB (pm/W) = gain x Aeff(325 um2), random pol.", 13.4, gb, 0.30, True,
          "simulated co-polarised gain x 2/3")

    # ---- Clemson sapphire-derived aluminosilicate fibres (stretch: 26-30 mol% Al2O3) -------
    for fid, mol, n_mode, bfs in (("A", 26.0, 1.502, 13.163), ("B", 29.5, 1.512, 13.563)):
        v_meas = bfs * 1e9 * 1534e-9 / (2 * n_mode)
        v_sim = Glass({"Al2O3": mol_to_wt(mol, "Al2O3")}).properties(1534, P)["v_l"]
        check(checks, f"clemson_{fid}_velocity", "stretch", "Dragic/Ballato sapphire-derived fibres, US 9,139,467 B2 Tables 1-2",
              f"acoustic velocity of {mol} mol% Al2O3 fibre {fid} from BFS and mode index (m/s)", round(v_meas, 1), round(v_sim, 1), 0.03, True,
              "far beyond the dataset limit; tests how far the linear Al2O3 coefficient extrapolates")

    summary = {k: sum(c["status"] == k for c in checks) for k in ("PASS", "FAIL", "ERROR")}
    roles = sorted({c["role"] for c in checks})
    summary["by_role"] = {r: {k: sum(c["status"] == k and c["role"] == r for c in checks) for k in ("PASS", "FAIL", "ERROR")} for r in roles}
    report = {"date": time.strftime("%Y-%m-%d %H:%M"), "params_version": P.get("version"), "minutes": round((time.time() - t0) / 60, 1),
              "summary": summary, "checks": checks}
    (OUT / "validation_report.json").write_text(json.dumps(report, indent=2, default=str))
    lines = [f"# Validation vs published measurements ({report['date']}, params {report['params_version']})", "",
             f"PASS {summary['PASS']}  FAIL {summary['FAIL']}  ERROR {summary['ERROR']}", "",
             "By role: " + "; ".join(f"{r}: {v['PASS']} pass / {v['FAIL']} fail" for r, v in summary["by_role"].items()), "",
             "Roles: fit = used for calibration; held-out = never used for fitting; held-out* = held-out with an assumed composition;",
             "physics = internal consistency; theory = closed-form textbook result; cross-check = model value from a paper;",
             "source = paper the coefficient was taken from;",
             "stretch = outside the dataset range; ambiguous = the paper's quantity definition is unclear (listed, not counted).", "",
             "| status | check | role | measured | simulated | error | tolerance | source |", "|---|---|---|---|---|---|---|---|"]
    for c in checks:
        e = "" if c["error"] is None else (f"{100*c['error']:+.1f}%" if c["relative"] else f"{c['error']:+.4g}")
        t = f"{100*c['tolerance']:.0f}%" if c["relative"] else f"{c['tolerance']:g}"
        lines.append(f"| {c['status']} | {c['quantity']} | {c['role']} | {c['measured']} | {c['simulated']} | {e} | {t} | {c['source']} |")
    lines += ["", "Notes:"] + [f"- {c['id']}: {c['note']}" for c in checks if c["note"]]
    (OUT / "validation_report.md").write_text("\n".join(lines) + "\n")
    say(f"VALIDATION DONE  PASS {summary['PASS']}  FAIL {summary['FAIL']}  ERROR {summary['ERROR']}  -> {OUT}")


if __name__ == "__main__":
    main()
