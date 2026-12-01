"""Run NumBAT on many fibre designs in parallel and store compact records.

    python dataset/runner.py --specs specs.jsonl --out data/run1 --workers 30

* every design runs in its own OS process (NumBAT state isolation, hard
  timeout, a crash never takes the batch down);
* materials come from the calibrated glass model (calibration/glass_params.json)
  and are passed in memory, not as files;
* plots are disabled; only numbers and a resampled gain spectrum are kept;
* records append to <out>/records.jsonl -- re-running skips finished ids, so a
  stopped job resumes where it left off.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import multiprocessing as mp
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.physics.glass import Glass, load_params, silica_index  # noqa: E402
from app.physics.leaky_acoustic import leaky_mode  # noqa: E402
from app.services import solver_process  # noqa: E402

SPECTRUM_POINTS = 256
SPECTRUM_HALF_SPAN_GHZ = 0.3
OUTPUTS_OFF = {k: False for k in ("em_mode_heatmaps_e", "em_mode_heatmaps_h", "ac_mode_heatmaps", "ac_mode_cuts_1d", "gain_spectrum_linear",
                                  "gain_spectrum_log", "gain_spectrum_db", "gain_spectrum_zoom", "export_spectrum_csv",
                                  "write_em_field_data", "write_ac_field_data")}


# Per-design failure codes (see station/ERROR_CODES.md)
FAILURE_CODES = {
    "F100": "timeout: solve exceeded --timeout",
    "F110": "NumBAT not importable in the worker (synthetic result)",
    "F120": "NumBAT aborted: mesh / Gmsh problem",
    "F121": "NumBAT aborted: invalid structure (domain, layers)",
    "F122": "NumBAT aborted: eigen-solver (ARPACK/UMFPACK) failure",
    "F129": "NumBAT aborted: other (see log_tail)",
    "F130": "Python exception in the workflow",
    "F150": "solver process crashed without a result (segfault or out of memory)",
    "F190": "runner internal error",
}


def classify_failure(error: str | None, log_tail: str) -> str:
    text = f"{error or ''}\n{log_tail}".lower()
    if "numbat aborted" in text or "fatal error" in text:
        if "gmsh" in text or "mesh" in text or ".geo" in text:
            return "F120"
        if "domain" in text or "structure" in text or "cylinder" in text:
            return "F121"
        if "arpack" in text or "umfpack" in text or "eigen" in text or "convergence" in text:
            return "F122"
        return "F129"
    if "exit code" in text:
        return "F150"
    return "F130"


def code_version() -> str:
    version_file = ROOT / "VERSION.txt"  # written into offline bundles (no git on the station)
    if version_file.exists():
        return version_file.read_text().strip()
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=10).stdout.strip() or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


def solver_settings(spec: dict[str, Any]) -> dict[str, Any]:
    """Per-design solver choices (validated in phase 2; keep in one place)."""
    structured = [r["outer_radius_um"] for r in spec["rings"]] or [5.0]
    last_feature = structured[-1]
    solve_r = min(spec["cladding"]["outer_radius_um"], max(20.0, 1.3 * last_feature + 8.0))
    # 3 fine windows (centre +/- one): in every calibration run the strongest
    # mode was in the first window; the neighbours guard against prescan error.
    return {"radial_resolution": 120, "em_modes": 20, "acoustic_modes": 60, "solve_cladding_radius_um": round(solve_r, 3), "ac_refine_windows": 3,
            # ~40k nodes: SMF-28 at R=120 needs 16k; 40k keeps the finest designs at a few minutes.
            "mesh_node_budget": 40000}


def build_job(spec: dict[str, Any], params: dict[str, Any], override: dict[str, Any] | None = None) -> tuple[dict, dict, dict]:
    wl = spec["wavelength_nm"]
    inline: dict[str, dict] = {}
    layers = []
    props = []
    all_rings = spec["rings"] + [spec["cladding"]]
    for i, ring in enumerate(all_rings):
        name = f"{spec['id']}_L{i:02d}"
        glass = Glass(ring["composition"])
        inline[name] = glass.numbat_material(name, wl, params)
        q = glass.properties(wl, params)
        props.append({k: q[k] for k in ("n", "rho", "v_l", "v_s", "p12", "eta11")})
        layers.append({"id": f"L{i:02d}", "name": f"L{i:02d}", "material_id": name, "radius_um": ring["outer_radius_um"], "color": "#888888", "visible": True})
    s = solver_settings(spec) | (override or {})
    geometry = {"name": spec["id"], "type": "concentric_circular_fiber", "layers": layers}
    simulation = {
        "project_name": spec["id"], "wavelength_nm": wl, "em_modes": s["em_modes"], "acoustic_modes": s["acoustic_modes"],
        "pump_mode": 0, "stokes_mode": 0, "mesh": {"radial_resolution": s["radial_resolution"], "boundary_padding_um": 8.0, "polynomial_order": 2},
        "advanced": {"solve_cladding_radius_um": s["solve_cladding_radius_um"], "fixed_q": None, "outputs": OUTPUTS_OFF,
                     "ac_refine_windows": s["ac_refine_windows"], "mesh_node_budget": s["mesh_node_budget"], "inline_materials": inline},
    }
    return geometry, simulation, {"settings": s, "layer_props": props}


def resample_spectrum(summed: dict[str, Any]) -> dict[str, Any] | None:
    f = np.asarray(summed.get("frequency_ghz") or [], dtype=float)
    g = np.asarray(summed.get("total") or [], dtype=float)
    if len(f) < 3 or summed.get("peak_frequency_ghz") is None:
        return None
    centre = float(summed["peak_frequency_ghz"])
    grid = np.linspace(-SPECTRUM_HALF_SPAN_GHZ, SPECTRUM_HALF_SPAN_GHZ, SPECTRUM_POINTS)
    values = np.interp(centre + grid, f, g, left=np.nan, right=np.nan)
    return {"centre_ghz": centre, "half_span_ghz": SPECTRUM_HALF_SPAN_GHZ, "gain": [None if math.isnan(v) else round(float(v), 7) for v in values]}


def extract(spec: dict, meta: dict, result: dict) -> dict[str, Any]:
    summary = result.get("summary", {})
    scan = result.get("acoustic_scan", {})
    summed = scan.get("summed_spectrum", {})
    clad_n = meta["layer_props"][-1]["n"]
    n_eff = summary.get("pump_n_eff")
    top = sorted(result.get("acoustic_modes", []), key=lambda a: -abs(a["gain_total"]))[:5]
    guided = bool(n_eff is not None and n_eff > clad_n)
    est = (scan.get("estimator") or {}).get("bfs_ghz")
    offset = None if est is None or summed.get("peak_frequency_ghz") is None else round((summed["peak_frequency_ghz"] - est) * 1e3, 3)
    # Confidence of the spectral outputs (FWHM, gain), from the convergence study
    # (validation/results/convergence_report.md): when NumBAT's peak agrees with the 1-D
    # core-mode estimate within 1 MHz the design has one clean core acoustic line and its
    # FWHM/gain move <= 3 % under finer mesh / bigger domain / more modes; otherwise
    # (multi-peak, leaky, weakly coupled) they moved 8-50 %. BFS is reliable either way (<~1 MHz).
    # Acoustically anti-guiding core (highest-index layer faster than the cladding, e.g. Al2O3):
    # the response leaks into the cladding, and even a clean-looking single peak depended on
    # the truncated domain in the convergence study (ref-al-antiguide: FWHM moved 34-60 %).
    props = meta["layer_props"]
    core = max(props[:-1], key=lambda q: q["n"]) if len(props) > 1 else props[0]
    anti_guided = core["v_l"] > props[-1]["v_l"] * (1 + 1e-4)
    confidence = "high" if guided and not anti_guided and offset is not None and abs(offset) <= 1.0 else "low"
    return {
        "n_eff": n_eff,
        "guided": guided,
        "spectral_confidence": confidence,
        "acoustic_anti_guided": anti_guided,
        "scalar_bfs_offset_mhz": offset,
        "dehybridized": summed.get("dehybridized"),
        "q_ac_per_m": summary.get("q_ac_per_m"),
        "bfs_ghz": summed.get("peak_frequency_ghz"),
        "peak_gain_per_w_m": summed.get("peak_gain"),
        "fwhm_mhz": summed.get("fwhm_mhz"),
        "mode_peak_gain": summary.get("peak_gain_total"),
        "top_modes": [{k: m.get(k) for k in ("frequency_ghz", "gain_total", "gain_pe", "gain_mb", "linewidth_hz", "q_factor")} for m in top],
        "spectrum": resample_spectrum(summed),
        "scalar_estimate": scan.get("estimator"),
        "mesh_nodes": (result.get("mesh") or {}).get("nodes"),
        "qc": {
            "warnings": result.get("warnings", []),
            "band_covered": scan.get("band_covered"),
            "prescan_band_covered": (scan.get("prescan") or {}).get("band_covered"),
            "mesh_coarsened": (result.get("mesh") or {}).get("coarsened_retries", 0),
            "modes_in_spectrum": summed.get("mode_count"),
        },
    }


REFINE_SETTINGS = {"radial_resolution": 180, "mesh_node_budget": 120000}  # NumBAT Fortran limit ~150k nodes
STRICT_SETTINGS = REFINE_SETTINGS | {"acoustic_modes": 120, "ac_refine_windows": 5}  # audit solves (+1.5x domain)
ENSEMBLE_FACTORS = (1.15, 1.30, 1.45)  # extra solve radii (x dataset radius) for low-confidence designs
# Acoustically anti-guided cores (Al2O3-rich SBS designs, pure-silica core / F cladding):
# 4 members left 11-29 % split-half spread and 8 members still 16-45 % (ensemble_report_antiguided8):
# box-mode averaging does not converge for leaky responses. BFS is solid (< 0.3 MHz); FWHM/gain
# stay 'low' until a radiation-boundary model exists, so keep the cheaper 4-member ensemble.
ENSEMBLE_FACTORS_LEAKY = ENSEMBLE_FACTORS


def _solve(spec: dict, params: dict, work: Path, timeout_s: float, override: dict[str, Any] | None, tag: str = "") -> tuple[dict[str, Any], dict | None]:
    t0 = time.time()
    geometry, simulation, meta = build_job(spec, params, override)
    out_dir = work / (spec["id"] + tag)
    out_dir.mkdir(parents=True, exist_ok=True)
    result_path, error_path, log_path = out_dir / "result.json", out_dir / "error.json", out_dir / "run.log"
    proc = mp.get_context("spawn").Process(target=solver_process.child_main, args=(geometry, simulation, str(out_dir), str(log_path), str(result_path), str(error_path)), daemon=True)
    proc.start()
    proc.join(timeout_s)
    record: dict[str, Any] = {"id": spec["id"], "spec": spec, "solver": meta["settings"], "layer_props": meta["layer_props"]}
    summed = None
    if proc.is_alive():
        proc.kill(); proc.join(5)
        record.update(status="timeout", error=f"exceeded {timeout_s:.0f} s", error_code="F100")
    elif result_path.exists():
        result = json.loads(result_path.read_text())
        if result.get("is_synthetic"):
            record.update(status="failed", error="NumBAT not available (synthetic result)", error_code="F110")
        else:
            record.update(status="done", outputs=extract(spec, meta, result))
            summed = (result.get("acoustic_scan") or {}).get("summed_spectrum")
    else:
        err = json.loads(error_path.read_text()).get("error") if error_path.exists() else f"exit code {proc.exitcode}"
        tail = log_path.read_text(errors="replace")[-1500:] if log_path.exists() else ""
        record.update(status="failed", error=err, log_tail=tail, error_code=classify_failure(err, tail))
    record["seconds"] = round(time.time() - t0, 1)
    if record["status"] == "done":
        shutil.rmtree(out_dir, ignore_errors=True)
    return record, summed


def _spectrum_stats(f: np.ndarray, g: np.ndarray) -> tuple[float, float, float | None]:
    k = int(np.argmax(g))
    half = g[k] / 2
    lo, hi = k, k
    while lo > 0 and g[lo] > half:
        lo -= 1
    while hi < len(g) - 1 and g[hi] > half:
        hi += 1
    fwhm = float(f[hi] - f[lo]) * 1e3 if 0 < lo and hi < len(g) - 1 else None
    return float(f[k]), float(g[k]), fwhm


def combine_spectra(spectra: list[dict]) -> dict[str, Any] | None:
    """Average summed spectra of the same design solved with different truncation radii.
    The box modes of the truncated cladding move with the radius; averaging samples the
    continuum of the real (absorbing-coated) cladding."""
    spectra = [s for s in spectra if s and s.get("frequency_ghz")]
    if not spectra:
        return None
    lo = min(min(s["frequency_ghz"]) for s in spectra)
    hi = max(max(s["frequency_ghz"]) for s in spectra)
    grid = np.arange(lo, hi, 0.00025)
    stack = np.array([np.interp(grid, s["frequency_ghz"], s["total"], left=0.0, right=0.0) for s in spectra])
    mean = stack.mean(axis=0)
    peak_f, peak_g, fwhm = _spectrum_stats(grid, mean)
    stride = max(1, len(grid) // 2000)
    return {"frequency_ghz": [round(float(x), 6) for x in grid[::stride]], "total": [float(x) for x in mean[::stride]],
            "peak_frequency_ghz": round(peak_f, 6), "peak_gain": peak_g, "fwhm_mhz": None if fwhm is None else round(fwhm, 4),
            "_stack": stack, "_grid": grid}


def leaky_line(record: dict, spec: dict, o: dict, members: list[dict]) -> dict | None:
    """Anti-guided core: line = material (closed-form viscous linewidth of the core glass, checked
    against NumBAT within ~1 % in validation) + radiation leakage (outgoing-wave 1-D leaky mode).
    Peak gain = ensemble-mean integrated coupling (peak x FWHM, stable to ~1-11 % across radii)
    divided by that linewidth."""
    props = record["layer_props"]
    n_eff = o.get("n_eff")
    q = o.get("q_ac_per_m")
    if n_eff is None or q is None or not o.get("bfs_ghz"):
        return None
    radii = [r["outer_radius_um"] for r in spec["rings"]]
    lm = leaky_mode(radii, [p["v_l"] for p in props], spec["wavelength_nm"], n_eff, guess_hz=o["bfs_ghz"] * 1e9)
    if not lm.get("converged"):
        return None
    core = max(props[:-1], key=lambda x: x["n"]) if len(props) > 1 else props[0]
    mat_mhz = core["eta11"] * q * q / core["rho"] / (2 * math.pi) / 1e6
    leak_mhz = lm["leak_fwhm_hz"] / 1e6
    fwhm = mat_mhz + leak_mhz
    areas = [m["peak_gain_per_w_m"] * m["fwhm_mhz"] for m in members if m.get("peak_gain_per_w_m") and m.get("fwhm_mhz")]
    if not areas:
        return None
    area = float(np.mean(areas))
    return {"fwhm_mhz": round(fwhm, 3), "peak_gain_per_w_m": area / fwhm, "material_fwhm_mhz": round(mat_mhz, 3), "leak_fwhm_mhz": round(leak_mhz, 3),
            "leaky_bfs_ghz": round(lm["f_hz"] * 1e-9, 6), "area_spread_pct": round(float(np.std(areas) / area * 100), 2), "members": len(areas)}


def lorentz_spectrum(bfs_ghz: float, fwhm_mhz: float, peak: float) -> dict:
    grid = np.linspace(-SPECTRUM_HALF_SPAN_GHZ, SPECTRUM_HALF_SPAN_GHZ, SPECTRUM_POINTS)
    h = fwhm_mhz * 1e-3 / 2
    return {"centre_ghz": bfs_ghz, "half_span_ghz": SPECTRUM_HALF_SPAN_GHZ, "gain": [round(float(peak * h * h / (h * h + x * x)), 7) for x in grid]}


def _run_core(spec: dict, params: dict, work: Path, timeout_s: float, override: dict[str, Any] | None, ensemble: bool, refine: bool) -> dict[str, Any]:
    record, summed = _solve(spec, params, work, timeout_s, override)
    o = record.get("outputs") or {}
    if refine and record["status"] == "done" and ((o.get("qc") or {}).get("mesh_coarsened") or 0) >= 2:
        # NumBAT's node limit forced a coarser mesh: re-solve with a finer mesh / larger budget
        fine_ov = (override or {}) | REFINE_SETTINGS
        rec_f, sum_f = _solve(spec, params, work, timeout_s, fine_ov, tag="_fine")
        if rec_f["status"] == "done" and sum_f:
            rec_f["seconds"] += record["seconds"]
            rec_f["outputs"]["refined"] = {"reason": f"mesh coarsened {o['qc']['mesh_coarsened']}x",
                                           "coarse": {k: o.get(k) for k in ("bfs_ghz", "fwhm_mhz", "peak_gain_per_w_m")},
                                           "fine_mesh_coarsened": (rec_f["outputs"].get("qc") or {}).get("mesh_coarsened"),
                                           "coarse_nodes": o.get("mesh_nodes"), "fine_nodes": rec_f["outputs"].get("mesh_nodes")}
            record, summed, override = rec_f, sum_f, fine_ov
            o = record["outputs"]
        else:
            record["seconds"] += rec_f["seconds"]
    if not (ensemble and record["status"] == "done" and o.get("guided") and o.get("spectral_confidence") == "low" and summed):
        return record
    base_r = record["solver"]["solve_cladding_radius_um"]
    clad_r = spec["cladding"]["outer_radius_um"]
    radii, members, spectra = [base_r], [{k: o.get(k) for k in ("bfs_ghz", "fwhm_mhz", "peak_gain_per_w_m")}], [summed]
    factors = ENSEMBLE_FACTORS_LEAKY if o.get("acoustic_anti_guided") else ENSEMBLE_FACTORS
    for i, fct in enumerate(factors):
        r = round(min(clad_r, base_r * fct), 3)
        if r in radii:
            continue
        rec_i, sum_i = _solve(spec, params, work, timeout_s, (override or {}) | {"solve_cladding_radius_um": r}, tag=f"_e{i}")
        record["seconds"] += rec_i["seconds"]
        if rec_i["status"] != "done" or not sum_i:
            continue
        oi = rec_i["outputs"]
        radii.append(r); spectra.append(sum_i)
        members.append({k: oi.get(k) for k in ("bfs_ghz", "fwhm_mhz", "peak_gain_per_w_m")})
    if len(spectra) < 2:
        return record
    comb = combine_spectra(spectra)
    # split-half check: (members 0, 2) vs (1, 3) -> is the averaged answer itself stable?
    halves = [combine_spectra(spectra[0::2]), combine_spectra(spectra[1::2])] if len(spectra) >= 4 else None
    split = None
    if halves and all(h and h["fwhm_mhz"] for h in halves) and comb["fwhm_mhz"]:
        split = {"fwhm_pct": round(abs(halves[0]["fwhm_mhz"] - halves[1]["fwhm_mhz"]) / comb["fwhm_mhz"] * 100, 2),
                 "gain_pct": round(abs(halves[0]["peak_gain"] - halves[1]["peak_gain"]) / comb["peak_gain"] * 100, 2),
                 "bfs_mhz": round(abs(halves[0]["peak_frequency_ghz"] - halves[1]["peak_frequency_ghz"]) * 1e3, 3)}
    for k in ("_stack", "_grid"):
        comb.pop(k, None)
    if o.get("acoustic_anti_guided"):
        lm = leaky_line(record, spec, o, members)
        if lm:
            o["leaky_model"] = lm
            o["single_solve"] = members[0]
            o["numbat_ensemble"] = {"bfs_ghz": comb["peak_frequency_ghz"], "fwhm_mhz": comb["fwhm_mhz"], "peak_gain_per_w_m": comb["peak_gain"]}
            o["fwhm_mhz"], o["peak_gain_per_w_m"] = lm["fwhm_mhz"], lm["peak_gain_per_w_m"]
            o["spectrum"] = lorentz_spectrum(o["bfs_ghz"], lm["fwhm_mhz"], lm["peak_gain_per_w_m"])
            o["ensemble"] = {"radii_um": radii, "members": members, "split_half": split}
            o["spectral_confidence"] = "leaky_model"
            return record
    o["single_solve"] = members[0]
    o["bfs_ghz"], o["peak_gain_per_w_m"], o["fwhm_mhz"] = comb["peak_frequency_ghz"], comb["peak_gain"], comb["fwhm_mhz"]
    o["spectrum"] = resample_spectrum(comb)
    o["ensemble"] = {"radii_um": radii, "members": members, "split_half": split}
    if split and split["fwhm_pct"] <= 10 and split["gain_pct"] <= 10:
        o["spectral_confidence"] = "medium"
    return record


def audit_selected(design_id: str, fraction: float) -> bool:
    """Deterministic ~fraction of designs (same choice on every machine and every resume)."""
    if fraction <= 0:
        return False
    return int(hashlib.sha256(design_id.encode()).hexdigest()[:8], 16) % 10000 < fraction * 10000


def run_one(spec: dict, params: dict, work: Path, timeout_s: float, override: dict[str, Any] | None = None, ensemble: bool = True,
            refine: bool = True, audit_fraction: float = 0.0) -> dict[str, Any]:
    """Dataset policy (validation/results/convergence_report.md):
    * refine: designs whose mesh NumBAT forced to coarsen >= 2x are re-solved with REFINE_SETTINGS;
    * ensemble: low-confidence guided designs are re-solved at several truncation radii and
      averaged; anti-guided cores get the leaky-mode line model;
    * audit_fraction: that share of designs is also solved once with STRICT settings (finer mesh,
      1.5x domain, 2x modes); outputs['audit'] holds the difference = measured numerical error.
    override: replace solver settings (convergence studies); None = dataset policy."""
    record = _run_core(spec, params, work, timeout_s, override, ensemble, refine)
    o = record.get("outputs") or {}
    if record["status"] == "done" and audit_selected(spec["id"], audit_fraction):
        base_r = record["solver"]["solve_cladding_radius_um"]
        strict = (override or {}) | STRICT_SETTINGS | {"solve_cladding_radius_um": round(min(spec["cladding"]["outer_radius_um"], 1.5 * base_r), 3)}
        rec_a, _ = _solve(spec, params, work, timeout_s, strict, tag="_audit")
        record["seconds"] += rec_a["seconds"]
        ref = o.get("single_solve") or {k: o.get(k) for k in ("bfs_ghz", "fwhm_mhz", "peak_gain_per_w_m")}
        audit: dict[str, Any] = {"status": rec_a["status"], "settings": strict, "seconds": rec_a["seconds"]}
        if rec_a["status"] == "done":
            oa = rec_a["outputs"]
            audit["strict"] = {k: oa.get(k) for k in ("bfs_ghz", "fwhm_mhz", "peak_gain_per_w_m")}
            if oa.get("bfs_ghz") and ref.get("bfs_ghz"):
                audit["d_bfs_mhz"] = round((oa["bfs_ghz"] - ref["bfs_ghz"]) * 1e3, 3)
            if oa.get("fwhm_mhz") and ref.get("fwhm_mhz"):
                audit["d_fwhm_pct"] = round((oa["fwhm_mhz"] / ref["fwhm_mhz"] - 1) * 100, 2)
            if oa.get("peak_gain_per_w_m") and ref.get("peak_gain_per_w_m"):
                audit["d_gain_pct"] = round((oa["peak_gain_per_w_m"] / ref["peak_gain_per_w_m"] - 1) * 100, 2)
        o["audit"] = audit
    return record


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--specs", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--timeout", type=float, default=1800.0)
    ap.add_argument("--limit", type=int, default=0, help="stop after this many new designs (0 = all)")
    ap.add_argument("--audit-fraction", type=float, default=0.05, help="share of designs re-solved with strict settings (numerical-error audit)")
    ap.add_argument("--no-refine", action="store_true", help="do not re-solve designs whose mesh had to be coarsened >= 2x")
    a = ap.parse_args()
    os.environ.setdefault("MPLBACKEND", "Agg")
    a.out.mkdir(parents=True, exist_ok=True)
    work = a.out / "work"
    records_path = a.out / "records.jsonl"
    done_ids = set()
    if records_path.exists():
        for line in records_path.read_text().splitlines():
            try:
                done_ids.add(json.loads(line)["id"])
            except Exception:  # noqa: BLE001 - tolerate a torn last line
                pass
    specs = [json.loads(l) for l in a.specs.read_text().splitlines() if l.strip()]
    todo = [s for s in specs if s["id"] not in done_ids]
    if a.limit:
        todo = todo[: a.limit]
    params = load_params()
    header = {"code_version": code_version(), "glass_params_version": params.get("version"), "started": time.strftime("%Y-%m-%d %H:%M:%S"),
              "workers": a.workers, "specs": str(a.specs), "todo": len(todo), "already_done": len(done_ids),
              "refine": not a.no_refine, "audit_fraction": a.audit_fraction}
    (a.out / f"run_{time.strftime('%Y%m%d_%H%M%S')}.json").write_text(json.dumps(header | {"glass_params": params}, indent=2))
    print(json.dumps(header), flush=True)

    lock = threading.Lock()
    counters = {"done": 0, "failed": 0, "timeout": 0}
    codes: dict[str, int] = {}
    t_start = time.time()

    def task(spec: dict) -> None:
        try:
            rec = run_one(spec, params, work, a.timeout, refine=not a.no_refine, audit_fraction=a.audit_fraction)
        except Exception as exc:  # noqa: BLE001
            rec = {"id": spec["id"], "spec": spec, "status": "failed", "error": f"runner: {exc}", "trace": traceback.format_exc(), "error_code": "F190"}
        rec["code_version"] = header["code_version"]
        rec["glass_params_version"] = header["glass_params_version"]
        with lock:
            with records_path.open("a") as fh:
                fh.write(json.dumps(rec) + "\n")
            counters[rec["status"]] = counters.get(rec["status"], 0) + 1
            if rec.get("error_code"):
                codes[rec["error_code"]] = codes.get(rec["error_code"], 0) + 1
            n = sum(counters.values())
            rate = n / max(time.time() - t_start, 1) * 3600
            print(f"[{time.strftime('%H:%M:%S')}] {n}/{len(todo)} {rec['id']} {rec['status']} {rec.get('seconds')}s "
                  f"{rec.get('error_code', '')} | {counters} {codes or ''} | {rate:.0f}/h", flush=True)

    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        list(pool.map(task, todo))
    print(f"finished: {counters} failure codes: {codes or 'none'}", flush=True)
    for code, n in sorted(codes.items()):
        print(f"  {code} x{n}: {FAILURE_CODES.get(code, '?')}", flush=True)


if __name__ == "__main__":
    main()
