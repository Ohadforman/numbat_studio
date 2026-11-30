"""Merge records.jsonl files into a flat Parquet table for training.

    python dataset/consolidate.py data/run1 data/run2 --out data/dataset.parquet
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd


def flatten(rec: dict) -> dict:
    spec = rec["spec"]
    out = rec.get("outputs") or {}
    row = {
        "id": rec["id"], "status": rec["status"], "family": spec["family"], "wavelength_nm": spec["wavelength_nm"],
        "n_rings": len(spec["rings"]), "seconds": rec.get("seconds"), "code_version": rec.get("code_version"),
        "glass_params_version": rec.get("glass_params_version"),
        "spec_json": json.dumps(spec), "layer_props_json": json.dumps(rec.get("layer_props")),
    }
    for key in ("n_eff", "guided", "spectral_confidence", "acoustic_anti_guided", "scalar_bfs_offset_mhz", "q_ac_per_m", "bfs_ghz", "peak_gain_per_w_m", "fwhm_mhz", "mode_peak_gain"):
        row[key] = out.get(key)
    if row.get("spectral_confidence") is None and out:  # records written before the label existed
        est = (out.get("scalar_estimate") or {}).get("bfs_ghz")
        if est is not None and out.get("bfs_ghz") is not None:
            row["scalar_bfs_offset_mhz"] = round((out["bfs_ghz"] - est) * 1e3, 3)
            row["spectral_confidence"] = "high" if out.get("guided") and abs(row["scalar_bfs_offset_mhz"]) <= 1.0 else "low"
    qc = out.get("qc") or {}
    row["qc_band_covered"] = qc.get("band_covered")
    row["qc_mesh_coarsened"] = qc.get("mesh_coarsened")
    row["qc_n_warnings"] = len(qc.get("warnings") or [])
    spectrum = out.get("spectrum") or {}
    row["spectrum_centre_ghz"] = spectrum.get("centre_ghz")
    row["spectrum_json"] = json.dumps(spectrum.get("gain")) if spectrum else None
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    rows = {}
    for run in a.runs:
        for line in (run / "records.jsonl").read_text().splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            rows[rec["id"]] = flatten(rec)  # later runs override earlier ones
    df = pd.DataFrame(rows.values())
    df.to_parquet(a.out, index=False)
    print(df["status"].value_counts().to_string())
    print(f"wrote {len(df)} rows to {a.out}")


if __name__ == "__main__":
    main()
