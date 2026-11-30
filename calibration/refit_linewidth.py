"""Second calibration step: refit the loss parameters from the verification run.

Model: FWHM(c) = s * F_base(c) * (1 + k * c), where F_base is the verified FWHM
with the previous k removed (it carries the nu^2 scaling and mode-confinement
effects). Fit s, k by least squares to the Nikles line FWHM = F0 + 1.4 c
through 35.8 MHz at c = 3, then verify with real runs.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_nikles_calibration as cal  # noqa: E402
from app.physics.glass import PARAMS_FILE  # noqa: E402


def main() -> None:
    report = json.loads((cal.OUT / "nikles1997_calibration.json").read_text())
    params = json.loads(PARAMS_FILE.read_text())
    k_old = params["k_eta"]["GeO2"]
    rows = [r for r in report["verify"] if r["status"] == "done" and r["fwhm_mhz"]]
    c = np.array([r["ge"] for r in rows]); f = np.array([r["fwhm_mhz"] for r in rows])  # c in mol%
    cw = np.array([r.get("ge_wt", r["ge"]) for r in rows])                                # glass model uses wt%
    base = f / (1 + k_old * cw)
    target = cal.TARGET["fwhm3"] + cal.TARGET["fwhm_slope"] * (c - 3)
    best = None
    for k in np.linspace(0.0, 0.3, 3001):
        model = base * (1 + k * cw)
        s = float(np.sum(model * target) / np.sum(model * model))
        err = float(np.sum((s * model - target) ** 2))
        if best is None or err < best[0]:
            best = (err, s, float(k))
    _, s, k = best
    params["version"] = "nikles1997-mol-v3"
    for key in ("eta11", "eta12", "eta44"):
        params["silica"][key] *= s
    params["k_eta"]["GeO2"] = k
    params["fit"]["linewidth_refit"] = {"scale": s, "k_eta_GeO2": k, "from": "verify v1"}
    cal.say(f"Refit: silica eta x{s:.4f} (cumulative x{params['fit']['eta_scale']*s:.3f}), k_eta(GeO2) = {k*100:.2f} %/unit")

    cal.ensure_workspace()
    store = cal.FileStore()
    runs = cal.RunService(store, cal.ExportService(), cal.ProjectService(store))
    labs = cal.LabService(store, runs)
    verify = cal.run_batch("v2", params, labs, runs)
    vs, vi = cal.linear(verify, "bfs_ghz"); ws, wi = cal.linear(verify, "fwhm_mhz")
    metrics = {"bfs3_ghz": vi + 3 * vs, "bfs_slope_mhz": vs * 1e3, "fwhm3_mhz": wi + 3 * ws, "fwhm_slope_mhz": ws}
    cal.say(f"Verified v2: BFS(3)={metrics['bfs3_ghz']:.4f} GHz (12.8138), slope {metrics['bfs_slope_mhz']:.1f} (-94), "
            f"FWHM(3)={metrics['fwhm3_mhz']:.2f} MHz (35.8), slope {metrics['fwhm_slope_mhz']:.2f} (1.4)")
    PARAMS_FILE.write_text(json.dumps(params, indent=2))
    report["refit_v2"] = {"params": params["fit"]["linewidth_refit"], "verify": verify, "metrics": metrics, "finished": time.strftime("%Y-%m-%d %H:%M:%S")}
    (cal.OUT / "nikles1997_calibration.json").write_text(json.dumps(report, indent=2, default=str))


if __name__ == "__main__":
    main()
