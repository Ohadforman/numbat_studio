"""Does radius-ensemble averaging make low-confidence spectra reproducible?

For every low-confidence design of the convergence study, run the dataset runner with the
ensemble enabled (base radius + 1.15/1.30/1.45 x) and report the split-half agreement
(average of members 0+2 vs 1+3). Before: single solves of these designs moved 8-182 %.
Writes validation/results/ensemble_report.{json,md}.
"""
from __future__ import annotations

import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "dataset"))

from app.physics.glass import load_params  # noqa: E402
from runner import run_one  # noqa: E402

OUT = Path(os.environ["SBS_RESULTS_DIR"]) if os.environ.get("SBS_RESULTS_DIR") else ROOT / "validation" / "results"
LOW = ["s3-000000000", "s3-000000001", "s3-000000007", "s3-000000008", "s3-000000010", "s3-000000011", "ref-al-antiguide"]
WORKERS = int(sys.argv[1]) if len(sys.argv) > 1 else 2
IDS = sys.argv[2:] or LOW  # optional explicit design ids
TAG = os.environ.get("ENSEMBLE_TAG", "")


def main() -> None:
    specs = [json.loads(l) for l in (ROOT / "validation" / "convergence_specs.jsonl").read_text().splitlines() if l.strip()]
    specs += [json.loads(l) for l in (ROOT / "station" / "reference_designs.jsonl").read_text().splitlines() if l.strip()]
    extra = ROOT / "validation" / "realistic_smoke_specs.jsonl"
    if extra.exists():
        specs += [json.loads(l) for l in extra.read_text().splitlines() if l.strip()]
    specs = [s for s in specs if s["id"] in IDS]
    params = load_params()
    rows = {}

    def work(spec):
        rec = run_one(spec, params, ROOT / "data" / "ensemble_work", timeout_s=3600)
        o = rec.get("outputs") or {}
        rows[spec["id"]] = {"family": spec.get("family"), "anti_guided": o.get("acoustic_anti_guided"), "status": rec["status"], "seconds": rec["seconds"], "confidence": o.get("spectral_confidence"),
                            "bfs_ghz": o.get("bfs_ghz"), "fwhm_mhz": o.get("fwhm_mhz"), "gain": o.get("peak_gain_per_w_m"),
                            "offset_mhz": o.get("scalar_bfs_offset_mhz"), "ensemble": o.get("ensemble"), "single": o.get("single_solve"),
                            "leaky_model": o.get("leaky_model"), "numbat_ensemble": o.get("numbat_ensemble")}
        print(time.strftime("%H:%M:%S"), spec["id"], json.dumps(rows[spec["id"]], default=str)[:400], flush=True)

    with ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(work, specs))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"ensemble_report{TAG}.json").write_text(json.dumps(rows, indent=2, default=str))
    lines = ["# Radius-ensemble averaging of low-confidence designs", "",
             "| design | confidence after | FWHM single -> ensemble (MHz) | gain single -> ensemble | split-half FWHM / gain / BFS | s |", "|---|---|---|---|---|---|"]
    for k, r in rows.items():
        e = r.get("ensemble") or {}
        sp = e.get("split_half") or {}
        sg = r.get("single") or {}
        lines.append(f"| {k} | {r['confidence']} | {sg.get('fwhm_mhz')} -> {r['fwhm_mhz']} | {sg.get('peak_gain_per_w_m') and round(sg['peak_gain_per_w_m'], 4)} -> {r['gain'] and round(r['gain'], 4)} | "
                     f"{sp.get('fwhm_pct')} % / {sp.get('gain_pct')} % / {sp.get('bfs_mhz')} MHz | {r['seconds']} |")
    lines += ["", "Leaky-mode line model (anti-guided cores):", "",
              "| design | material (MHz) | leakage (MHz) | FWHM (MHz) | gain | area spread | FEM ensemble FWHM |", "|---|---|---|---|---|---|---|"]
    for k, r in rows.items():
        lm = r.get("leaky_model")
        if lm:
            lines.append(f"| {k} | {lm['material_fwhm_mhz']} | {lm['leak_fwhm_mhz']} | {lm['fwhm_mhz']} | {lm['peak_gain_per_w_m']:.4f} | {lm['area_spread_pct']} % | {(r.get('numbat_ensemble') or {}).get('fwhm_mhz')} |")
    (OUT / f"ensemble_report{TAG}.md").write_text("\n".join(lines) + "\n")
    print("ENSEMBLE STUDY DONE")


if __name__ == "__main__":
    main()
