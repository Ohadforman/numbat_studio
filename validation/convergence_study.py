"""Numerical convergence of the dataset solver policy.

Re-solves a set of designs (the 12-design smoke set + the station reference designs)
with stricter settings and reports how much BFS, linewidth and peak gain move:
    fine_mesh   radial resolution 120 -> 180 and node budget 40k -> 120k (NumBAT max ~150k)
    big_domain  simulated cladding radius x1.5 (max 62.5 um)
    more_modes  60 -> 120 acoustic modes per window, 3 -> 5 refinement windows
The base values come from a fresh run with the dataset policy.
Writes validation/results/convergence_report.{json,md}.
"""
from __future__ import annotations

import json
import os
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "dataset"))

from app.physics.glass import load_params  # noqa: E402
from runner import run_one, solver_settings  # noqa: E402

OUT = Path(os.environ["SBS_RESULTS_DIR"]) if os.environ.get("SBS_RESULTS_DIR") else ROOT / "validation" / "results"  # station: results_station
WORK = ROOT / "data" / "convergence_work"
WORKERS = int(sys.argv[1]) if len(sys.argv) > 1 else 2
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 0


def variants(spec: dict) -> dict[str, dict]:
    base = solver_settings(spec)
    return {
        "base": {},
        "fine_mesh": {"radial_resolution": 180, "mesh_node_budget": 120000},
        "big_domain": {"solve_cladding_radius_um": round(min(spec["cladding"]["outer_radius_um"], 1.5 * base["solve_cladding_radius_um"]), 3)},
        "more_modes": {"acoustic_modes": 120, "ac_refine_windows": 5},
    }


def say(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def main() -> None:
    specs = [json.loads(l) for l in (ROOT / "validation" / "convergence_specs.jsonl").read_text().splitlines() if l.strip()]  # 12 validated-set designs (seed 3)
    specs += [json.loads(l) for l in (ROOT / "station" / "reference_designs.jsonl").read_text().splitlines() if l.strip()]
    if LIMIT:
        specs = specs[:LIMIT]
    params = load_params()
    jobs = [(spec, name, ov) for spec in specs for name, ov in variants(spec).items()]
    say(f"{len(specs)} designs x {len(jobs) // len(specs)} variants = {len(jobs)} solves, {WORKERS} workers")
    results: dict[str, dict[str, dict]] = {}

    def work(job):
        spec, name, ov = job
        rec = run_one(spec, params, WORK / name, timeout_s=3600, override=ov, ensemble=False, refine=False)  # single solves on purpose
        o = rec.get("outputs") or {}
        row = {"status": rec["status"], "seconds": rec["seconds"], "bfs_ghz": o.get("bfs_ghz"), "fwhm_mhz": o.get("fwhm_mhz"),
               "gain": o.get("peak_gain_per_w_m"), "nodes": o.get("mesh_nodes"), "coarsened": (o.get("qc") or {}).get("mesh_coarsened"),
               "guided": o.get("guided"), "error_code": rec.get("error_code")}
        results.setdefault(spec["id"], {})[name] = row
        say(f"{spec['id']:22s} {name:10s} {row}")

    with ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(work, jobs))

    deltas: dict[str, dict[str, list[float]]] = {}
    for sid, rows in results.items():
        b = rows.get("base", {})
        if b.get("status") != "done" or not b.get("guided"):
            continue
        for name, r in rows.items():
            if name == "base" or r.get("status") != "done":
                continue
            d = deltas.setdefault(name, {"bfs_mhz": [], "fwhm_pct": [], "gain_pct": []})
            if r["bfs_ghz"] and b["bfs_ghz"]:
                d["bfs_mhz"].append(abs(r["bfs_ghz"] - b["bfs_ghz"]) * 1e3)
            if r["fwhm_mhz"] and b["fwhm_mhz"]:
                d["fwhm_pct"].append(abs(r["fwhm_mhz"] / b["fwhm_mhz"] - 1) * 100)
            if r["gain"] and b["gain"]:
                d["gain_pct"].append(abs(r["gain"] / b["gain"] - 1) * 100)
    stats = {v: {k: {"median": round(statistics.median(x), 3), "max": round(max(x), 3), "n": len(x)} for k, x in d.items() if x} for v, d in deltas.items()}
    report = {"date": time.strftime("%Y-%m-%d %H:%M"), "params": params.get("version"), "stats": stats, "results": results}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "convergence_report.json").write_text(json.dumps(report, indent=2))
    lines = [f"# Solver convergence of the dataset policy ({report['date']})", "",
             "Change relative to the dataset settings (guided designs only):", "",
             "| variant | BFS median / max (MHz) | FWHM median / max (%) | gain median / max (%) | n |", "|---|---|---|---|---|"]
    for v, st in stats.items():
        f = lambda k: f"{st[k]['median']} / {st[k]['max']}" if k in st else "-"
        lines.append(f"| {v} | {f('bfs_mhz')} | {f('fwhm_pct')} | {f('gain_pct')} | {st.get('bfs_mhz', {}).get('n', 0)} |")
    lines += ["", "| design | variant | status | BFS (GHz) | FWHM (MHz) | gain | nodes | coarsened | s |", "|---|---|---|---|---|---|---|---|---|"]
    for sid, rows in results.items():
        for name in ("base", "fine_mesh", "big_domain", "more_modes"):
            r = rows.get(name, {})
            lines.append(f"| {sid} | {name} | {r.get('status')} | {r.get('bfs_ghz')} | {r.get('fwhm_mhz')} | {r.get('gain') and round(r['gain'], 4)} | {r.get('nodes')} | {r.get('coarsened')} | {r.get('seconds')} |")
    (OUT / "convergence_report.md").write_text("\n".join(lines) + "\n")
    say("CONVERGENCE DONE")
    print("\n".join(lines[:10]))


if __name__ == "__main__":
    main()
