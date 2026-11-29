"""Real NumBAT validation runs through NumBAT Studio's own service layer.

Round 1 (before the n_eff fix) showed every run solving cladding modes.
Round 2:
B2. Full 125 um cladding, fixed n_eff seed                     : single run
D.  Cladding truncated at 20 um (~5 core radii)                : single run
E.  Truncation sensitivity: 15 / 20 / 30 um                    : Lab sweep
F.  Mesh convergence of D at R = 120, 180, 240                 : Lab convergence

Results appear in the GUI (projects/scratch) and are summarised in
tools/real_runs_report.json.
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
from app.services.project_service import ProjectService  # noqa: E402
from app.services.run_service import RunService  # noqa: E402

GEOMETRY = {
    "name": "Standard Fiber (SMF-28 like)",
    "type": "concentric_circular_fiber",
    "layers": [
        {"id": "core", "name": "Core", "material_id": "germania_doped_silica", "radius_um": 4.1, "color": "#28b4ff", "visible": True},
        {"id": "cladding", "name": "Cladding", "material_id": "silica_fused", "radius_um": 62.5, "color": "#6058ff", "visible": True},
    ],
    "show_jacket_overlay": False,
}
BASE_SIM = {"project_name": "real-check", "wavelength_nm": 1550.0, "em_modes": 20, "acoustic_modes": 60, "pump_mode": 0, "stokes_mode": 0}
TRUNC = {"advanced": {"solve_cladding_radius_um": 20.0}}

REPORT = ROOT / "tools" / "real_runs_report_round3.json"
report: dict = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "experiments": {}}


def save() -> None:
    REPORT.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")


def say(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def wait_run(runs: RunService, run_id: str, label: str) -> dict:
    t0 = time.time()
    while runs.get_run(run_id).status in ("queued", "running"):
        time.sleep(2)
    run = runs.get_run(run_id)
    entry = {"run_id": run_id, "status": run.status, "error": run.error, "seconds": round(time.time() - t0, 1), "summary": run.summary}
    if run.status == "done":
        result = json.loads(Path(run.result_path).read_text())
        entry["engine"] = result.get("engine")
        entry["warnings"] = result.get("warnings")
        entry["mesh"] = result.get("mesh")
        entry["em_neff"] = [m["effective_index"] for m in result.get("modes", [])]
        entry["acoustic"] = [{k: m[k] for k in ("mode", "frequency_ghz", "gain_total", "gain_pe", "gain_mb")} for m in result.get("acoustic_modes", [])]
    say(f"{label}: {run.status} in {entry['seconds']} s  summary={run.summary}  error={run.error}")
    return entry


def main() -> None:
    ensure_workspace()
    store = FileStore()
    runs = RunService(store, ExportService(), ProjectService(store))
    labs = LabService(store, runs)
    report["numbat"] = runs.adapter.status
    say(f"NumBAT: {runs.adapter.status}")
    if not runs.adapter.available:
        say("NumBAT not importable -- aborting (results would be synthetic).")
        save()
        return

    import os
    only_convergence = os.environ.get("ROUND", "3") == "3"
    for key, label, overrides in () if only_convergence else (
        ("B2_full_cladding", "B2 full cladding, fixed n_eff seed", {"project_name": "real-check B2 full cladding"}),
        ("D_truncated_20um", "D  cladding truncated at 20 um", {"project_name": "real-check D trunc20", **TRUNC}),
    ):
        say(f"Starting {label}")
        run = runs.create_run(RunRequest(geometry=GEOMETRY, simulation={**BASE_SIM, **overrides}))
        report["experiments"][key] = wait_run(runs, run.id, label)
        save()

    def lab_entry(lab_id: str, t0: float) -> dict:
        lab = labs.get_lab(lab_id)
        return {
            "lab_id": lab.id,
            "status": lab.status,
            "seconds": round(time.time() - t0, 1),
            "rows": lab.summary.get("rows"),
            "convergence": lab.summary.get("convergence"),
            "run_warnings": {rid: json.loads(Path(runs.get_run(rid).result_path).read_text()).get("warnings") for rid in lab.run_ids if runs.get_run(rid).status == "done"},
            "run_errors": {rid: runs.get_run(rid).error for rid in lab.run_ids if runs.get_run(rid).status != "done"},
        }

    def wait_lab(lab_id: str) -> None:
        while labs.get_lab(lab_id).status in ("queued", "running", "cancelling"):
            time.sleep(3)

    if not only_convergence:
      say("Starting E  truncation sensitivity (15, 20, 30 um), 3 workers")
      t0 = time.time()
      lab = labs.create_lab(LabCreateRequest(name="real-check E truncation", geometry=GEOMETRY, simulation={**BASE_SIM, "project_name": "real-check E", **TRUNC}, max_workers=3, sweeps=[{"parameter": "solve_cladding_radius", "values": [15, 20, 30]}]))
      wait_lab(lab.id)
      report["experiments"]["E_truncation"] = lab_entry(lab.id, t0)
      save()
      say(f"E: done in {report['experiments']['E_truncation']['seconds']} s")

    say("Starting F  mesh convergence of D (R = 120, 180, 240), 3 workers")
    t0 = time.time()
    lab = labs.create_convergence(ConvergenceRequest(name="real-check F convergence", geometry=GEOMETRY, simulation={**BASE_SIM, "project_name": "real-check F", **TRUNC}, max_workers=3))
    wait_lab(lab.id)
    report["experiments"]["F_convergence"] = lab_entry(lab.id, t0)
    save()
    say(f"F: {labs.get_lab(lab.id).status} in {report['experiments']['F_convergence']['seconds']} s  verdict={labs.get_lab(lab.id).summary.get('convergence', {}).get('message')}")
    report["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    save()
    say(f"Report written to {REPORT}")


if __name__ == "__main__":
    main()
