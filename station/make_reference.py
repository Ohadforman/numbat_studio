"""Solve the reference designs on the validated machine (the Mac) and store the expected
results that the station self-test compares against (check E231)."""
from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "dataset"))

from app.numbat_adapter.adapter import NumbatAdapter  # noqa: E402
from app.physics.glass import load_params  # noqa: E402
from runner import code_version, run_one  # noqa: E402


def main() -> None:
    specs = [json.loads(l) for l in (ROOT / "station" / "reference_designs.jsonl").read_text().splitlines() if l.strip()]
    params = load_params()
    work = Path(tempfile.mkdtemp())
    out = {"made": time.strftime("%Y-%m-%d %H:%M:%S"), "code_version": code_version(), "glass_params": params.get("version"),
           "numbat": NumbatAdapter().status, "designs": {}}
    for spec in specs:
        rec = run_one(spec, params, work, timeout_s=3600)
        print(spec["id"], rec["status"], rec.get("seconds"), rec.get("error"), flush=True)
        if rec["status"] == "done":
            o = rec["outputs"]
            out["designs"][spec["id"]] = {"bfs_ghz": o["bfs_ghz"], "n_eff": o["n_eff"], "peak_gain_per_w_m": o["peak_gain_per_w_m"],
                                          "fwhm_mhz": o["fwhm_mhz"], "mesh_nodes": o.get("mesh_nodes"), "seconds": rec["seconds"],
                                          "spectral_confidence": o.get("spectral_confidence")}
    (ROOT / "station" / "reference_expected.json").write_text(json.dumps(out, indent=2, default=str))
    print(json.dumps(out["designs"], indent=1))


if __name__ == "__main__":
    main()
