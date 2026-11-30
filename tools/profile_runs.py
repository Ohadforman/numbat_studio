"""Real NumBAT runs on the measured E003_1 preform profile (scaled to a 125 um fibre).

G. 12-ring staircase, solve truncated at 25 um                 : single run
I. Ring-count sensitivity: 8 and 15 rings                     : single runs (parallel)
H. Truncation sensitivity: 20 / 25 / 35 um                    : Lab sweep
J. Mesh convergence of G (R = 120, 180, 240)                  : Lab convergence
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import ensure_workspace  # noqa: E402
from app.persistence.file_store import FileStore  # noqa: E402
from app.schemas.lab import ConvergenceRequest, LabCreateRequest  # noqa: E402
from app.schemas.run import RunRequest  # noqa: E402
from app.services.export_service import ExportService  # noqa: E402
from app.services.lab_service import LabService  # noqa: E402
from app.services.profile_service import build_from_profile  # noqa: E402
from app.services.project_service import ProjectService  # noqa: E402
from app.services.run_service import RunService  # noqa: E402

PROFILE = Path.home() / "PycharmProjects" / "IFA_SIMULATION" / "E003_1_IndexProfile_25_288.txt"
REPORT = ROOT / "tools" / "profile_runs_report.json"
SIM = {"project_name": "E003_1 measured", "wavelength_nm": 1550.0, "em_modes": 20, "acoustic_modes": 60, "pump_mode": 0, "stokes_mode": 0,
       "advanced": {"solve_cladding_radius_um": 25.0}}
SMF = {"name": "SMF-28 regression", "type": "concentric_circular_fiber", "layers": [
    {"id": "core", "name": "Core", "material_id": "germania_doped_silica", "radius_um": 4.1, "color": "#28b4ff", "visible": True},
    {"id": "cladding", "name": "Cladding", "material_id": "silica_fused", "radius_um": 62.5, "color": "#6058ff", "visible": True}]}
report: dict = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "profile": str(PROFILE), "imports": {}, "experiments": {}}


def save() -> None:
    REPORT.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")


def say(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def summarize_run(runs: RunService, run_id: str) -> dict:
    run = runs.get_run(run_id)
    entry = {"run_id": run_id, "status": run.status, "error": run.error, "summary": run.summary}
    if run.status == "done":
        result = json.loads(Path(run.result_path).read_text())
        entry["warnings"] = result.get("warnings")
        entry["em_neff"] = [m["effective_index"] for m in result.get("modes", [])][:6]
        entry["acoustic_scan"] = result.get("acoustic_scan")
        acoustic = sorted(result.get("acoustic_modes", []), key=lambda a: -abs(a["gain_total"]))[:5]
        entry["top_acoustic"] = [{k: a[k] for k in ("frequency_ghz", "gain_total", "gain_pe", "gain_mb")} for a in acoustic]
    return entry


def wait_runs(runs: RunService, ids: list[str]) -> None:
    while any(runs.get_run(i).status in ("queued", "running") for i in ids):
        time.sleep(3)


def main() -> None:
    ensure_workspace()
    store = FileStore()
    runs = RunService(store, ExportService(), ProjectService(store))
    labs = LabService(store, runs)
    say(f"NumBAT: {runs.adapter.status}")
    text = PROFILE.read_text()

    geometries = {}
    for rings in (8, 12, 15):
        out = build_from_profile(text, name=f"E003_1 measured ({rings} rings)", fiber_diameter_um=125.0, rings=rings)
        geometries[rings] = out["geometry"]
        report["imports"][rings] = {"diagnostics": {k: v for k, v in out["diagnostics"].items() if k != "source_meta"}, "materials": out["materials"],
                                    "layers": [(l["name"], l["radius_um"]) for l in out["geometry"]["layers"]]}
        say(f"Imported {rings} rings: rms {out['diagnostics']['staircase_rms_delta_n']:.2e}, V={out['diagnostics']['v_number_1550']}")
    save()

    import os
    if os.environ.get("SKIP_SMF") != "1":
      say("R: SMF-28 regression with the coarse prescan (expect ~0.81 at 11.0498 GHz)")
      rid = runs.create_run(RunRequest(geometry=SMF, simulation={**SIM, "project_name": "SMF-28 regression", "advanced": {"solve_cladding_radius_um": 20.0}})).id
      wait_runs(runs, [rid])
      report["experiments"]["R_smf28_regression"] = summarize_run(runs, rid)
      s0 = runs.get_run(rid).summary
      say(f"  SMF-28: {runs.get_run(rid).status} gain={s0.get('peak_gain_total')} f={s0.get('dominant_acoustic_frequency_ghz')} err={runs.get_run(rid).error}")
      save()

    say("G + I: 12, 8, 15 rings at 25 um truncation (parallel processes)")
    t0 = time.time()
    ids = {rings: runs.create_run(RunRequest(geometry=geometries[rings], simulation={**SIM, "project_name": f"E003_1 {rings} rings"})).id for rings in (12, 8, 15)}
    wait_runs(runs, list(ids.values()))
    for rings, rid in ids.items():
        report["experiments"][f"rings_{rings}"] = summarize_run(runs, rid)
        s = runs.get_run(rid).summary
        say(f"  {rings} rings: {runs.get_run(rid).status} gain={s.get('peak_gain_total')} f={s.get('dominant_acoustic_frequency_ghz')} neff={s.get('pump_n_eff')} err={runs.get_run(rid).error}")
    report["experiments"]["G_I_seconds"] = round(time.time() - t0, 1)
    save()

    def run_lab(key: str, lab) -> None:
        t = time.time()
        while labs.get_lab(lab.id).status in ("queued", "running", "cancelling"):
            time.sleep(3)
        lab = labs.get_lab(lab.id)
        report["experiments"][key] = {"status": lab.status, "seconds": round(time.time() - t, 1), "rows": lab.summary.get("rows"),
                                      "convergence": lab.summary.get("convergence"),
                                      "errors": {r: runs.get_run(r).error for r in lab.run_ids if runs.get_run(r).status != "done"}}
        save()
        for row in sorted(lab.summary.get("rows") or [], key=lambda x: str(x)):
            say(f"  {key}: " + ", ".join(f"{k}={row.get(k)}" for k in ("solve_cladding_radius", "radial_resolution", "peak_gain_total", "dominant_acoustic_frequency_ghz") if k in row))
        if lab.summary.get("convergence"):
            say(f"  verdict: {lab.summary['convergence']['message']}")

    say("H: truncation 20 / 25 / 35 um")
    run_lab("H_truncation", labs.create_lab(LabCreateRequest(name="E003_1 truncation", geometry=geometries[12], simulation=SIM, max_workers=3,
                                                              sweeps=[{"parameter": "solve_cladding_radius", "values": [20, 25, 35]}])))
    say("J: mesh convergence R = 120 / 180 / 240")
    run_lab("J_convergence", labs.create_convergence(ConvergenceRequest(name="E003_1 convergence", geometry=geometries[12], simulation=SIM, max_workers=3)))
    report["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    save()
    say(f"Report written to {REPORT}")


if __name__ == "__main__":
    main()
