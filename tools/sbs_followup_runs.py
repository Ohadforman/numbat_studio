"""Follow-up: rerun the anti-guided designs (75 %, 100 % Al) with the scan
band extended to the fastest layer, plus a wider-cladding check for f=1."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tools"))

from sbs_suppression_runs import SIM, geometry, lab_rows, say  # noqa: E402
from app.config import ensure_workspace  # noqa: E402
from app.persistence.file_store import FileStore  # noqa: E402
from app.schemas.lab import LabCreateRequest  # noqa: E402
from app.services.export_service import ExportService  # noqa: E402
from app.services.lab_service import LabService  # noqa: E402
from app.services.project_service import ProjectService  # noqa: E402
from app.services.run_service import RunService  # noqa: E402

REPORT = ROOT / "tools" / "sbs_followup_report.json"


def main() -> None:
    ensure_workspace()
    store = FileStore()
    runs = RunService(store, ExportService(), ProjectService(store))
    labs = LabService(store, runs)
    report = {"started": time.strftime("%Y-%m-%d %H:%M:%S")}
    say("C: anti-guided designs with the full [V_min, V_max] band")
    lab = labs.create_lab(LabCreateRequest(name="10/130 anti-guided rerun", geometry=geometry("core10_130_Al100"), simulation=SIM, max_workers=3,
                                           sweeps=[{"parameter": "layer:core:material", "values": ["core10_130_Al075", "core10_130_Al100"]},
                                                   {"parameter": "solve_cladding_radius", "values": [25, 45]}]))
    report["C_antiguided"] = lab_rows(labs, runs, lab.id)
    report["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    REPORT.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    say(f"Report written to {REPORT}")


if __name__ == "__main__":
    main()
