"""Station -> Mac feedback report.

Collects everything the development side needs to judge the station's work into
ONE folder + zip:  <repo>/feedback/FEEDBACK_<host>_<time>/
    FEEDBACK.md        human-readable report (the first block is short enough to paste in chat)
    feedback.json      machine-readable version of the same numbers
    selftest.txt       latest self-test report
    validation_station.json / validation_diff  (if station validation was run)
    failures.jsonl     up to 50 failed/timeout records with log tails
    outliers.jsonl     up to 50 suspicious finished records
Codes: D2xx dataset findings, V3xx validation reproducibility (see station/ERROR_CODES.md).

Usage:  python station/make_feedback.py [--data-dir DIR]
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import platform
import shutil
import socket
import time
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FINDINGS: list[str] = []


def finding(code: str, msg: str) -> None:
    FINDINGS.append(f"{code} {msg}")


def code_version() -> str:
    v = ROOT / "VERSION.txt"
    if v.exists():
        return v.read_text().strip()
    try:
        import subprocess
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=10).stdout.strip() or "unknown"
    except Exception:  # noqa: BLE001
        return "unknown"


def pct(x: float | None) -> str:
    return "" if x is None else f"{x * 100:+.3f}%"


def q(a: np.ndarray, ps=(1, 50, 99)) -> list[float] | None:
    a = a[np.isfinite(a)]
    return [round(float(x), 4) for x in np.percentile(a, ps)] if len(a) else None


# ------------------------------------------------------------------ self-test
def selftest_section() -> dict[str, Any]:
    files = sorted(glob.glob(str(ROOT / "station" / "reports" / "selftest_*.json")))
    if not files:
        finding("D201", "no self-test report found: run station\\run_selftest.bat")
        return {}
    d = json.loads(Path(files[-1]).read_text())
    res = d.get("results", [])
    counts = collections.Counter(r["status"] for r in res)
    bad = [f"{r['status']} {r['code']} {r['title']}: {r['message'][:200]}" for r in res if r["status"] != "OK"]
    f = d.get("facts", {})
    g = f.get("gpu") or {}
    return {"file": Path(files[-1]).name, "started": d.get("started"), "counts": dict(counts), "not_ok": bad,
            "host": f.get("host"), "cpu": f.get("cpu"), "cores": [f.get("cores_physical"), f.get("cores_logical")],
            "ram_gb": [f.get("ram_available_gb"), f.get("ram_total_gb")], "numbat": (f.get("numbat") or {}).get("version"),
            "recommended_workers": f.get("recommended_workers"), "designs_per_hour_reference": f.get("expected_designs_per_hour_reference"),
            "gpu": {k: g.get(k) for k in ("gpu", "vram_gb", "capability", "torch", "tflops_bf16", "train_samples_per_s")},
            "scaling": f.get("scaling"), "txt": files[-1].replace(".json", ".txt")}


# ------------------------------------------------------------------ validation reproducibility
def validation_section(out_dir: Path) -> dict[str, Any]:
    mac = ROOT / "validation" / "results" / "validation_report.json"
    st = ROOT / "validation" / "results_station" / "validation_report.json"
    if not st.exists():
        finding("V300", "validation not run on the station (station\\run_station_validation.bat) - optional but recommended once")
        return {}
    a = {c["id"]: c for c in json.loads(mac.read_text())["checks"]} if mac.exists() else {}
    b = json.loads(st.read_text())
    rows, worst = [], 0.0
    for c in b["checks"]:
        ref = a.get(c["id"])
        d = None
        if ref and isinstance(ref.get("simulated"), (int, float)) and isinstance(c.get("simulated"), (int, float)) and ref["simulated"]:
            d = (c["simulated"] - ref["simulated"]) / abs(ref["simulated"])
            worst = max(worst, abs(d))
        rows.append({"id": c["id"], "station": c.get("simulated"), "mac": ref and ref.get("simulated"), "rel_diff": d, "status": c["status"],
                     "mac_status": ref and ref.get("status")})
        if ref and ref.get("status") != c["status"]:
            finding("V302", f"{c['id']}: {ref.get('status')} on the Mac but {c['status']} on the station")
    if worst > 1e-3:
        finding("V301", f"station validation differs from the Mac by up to {worst*100:.2f} % (expected < 0.1 %: same code, different NumBAT/BLAS build)")
    shutil.copy(st, out_dir / "validation_station.json")
    return {"summary": b.get("summary"), "max_rel_diff_vs_mac": round(worst, 6), "rows": rows}


# ------------------------------------------------------------------ dataset
def dataset_section(data_dir: Path, out_dir: Path) -> list[dict[str, Any]]:
    runs = []
    for rec_path in sorted(data_dir.glob("**/records.jsonl")):
        run_dir = rec_path.parent
        headers = sorted(run_dir.glob("run_*.json"))
        status, codes, fams, sets, pversions, cversions = (collections.Counter() for _ in range(6))
        coarsened, warn_kinds, wl, conf = collections.Counter(), collections.Counter(), [], collections.Counter()
        audits: dict[str, list] = {"high": [], "other": []}
        refined = 0
        secs, bfs, fwhm, gain, guided = [], [], [], [], []
        fails, outliers = [], []
        first_t = last_t = None
        n = 0
        with rec_path.open() as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    status["corrupt_line"] += 1
                    continue
                n += 1
                st = r.get("status")
                status[st] += 1
                spec = r.get("spec") or {}
                fams[spec.get("family")] += 1
                sets[spec.get("dopant_set", "?")] += 1
                pversions[r.get("glass_params_version")] += 1
                cversions[r.get("code_version")] += 1
                if r.get("seconds") is not None:
                    secs.append(r["seconds"])
                if spec.get("wavelength_nm"):
                    wl.append(spec["wavelength_nm"])
                if st != "done":
                    codes[r.get("error_code") or "?"] += 1
                    if len(fails) < 50:
                        fails.append({k: r.get(k) for k in ("id", "status", "error_code", "error", "seconds", "log_tail")} | {"spec": spec})
                    continue
                o = r.get("outputs") or {}
                qc = o.get("qc") or {}
                coarsened[qc.get("mesh_coarsened", 0)] += 1
                for w in qc.get("warnings") or []:
                    warn_kinds[w.split(":")[0].split("(")[0][:70]] += 1
                guided.append(bool(o.get("guided")))
                c = o.get("spectral_confidence")
                if c is None and (o.get("scalar_estimate") or {}).get("bfs_ghz") and o.get("bfs_ghz"):
                    c = "high" if o.get("guided") and abs(o["bfs_ghz"] - o["scalar_estimate"]["bfs_ghz"]) * 1e3 <= 1.0 else "low"
                conf[c or "?"] += 1
                if o.get("refined"):
                    refined += 1
                au = o.get("audit") or {}
                if au.get("status") == "done":
                    audits["high" if c == "high" else "other"].append((abs(au.get("d_bfs_mhz") or 0), abs(au.get("d_fwhm_pct") or 0), abs(au.get("d_gain_pct") or 0)))
                if o.get("guided"):
                    bfs.append(o.get("bfs_ghz") or np.nan)
                    fwhm.append(o.get("fwhm_mhz") or np.nan)
                    gain.append(o.get("peak_gain_per_w_m") or np.nan)
                    bad = []
                    if not o.get("fwhm_mhz"):
                        bad.append("no FWHM")
                    if (o.get("peak_gain_per_w_m") or 0) <= 0:
                        bad.append("gain <= 0")
                    if o.get("bfs_ghz") and not (6.0 < o["bfs_ghz"] < 20.0):
                        bad.append("BFS outside 6-20 GHz")
                    if qc.get("band_covered") is False:
                        bad.append("acoustic band not covered")
                    if bad and len(outliers) < 50:
                        outliers.append({"id": r.get("id"), "why": bad, "outputs": {k: o.get(k) for k in ("bfs_ghz", "fwhm_mhz", "peak_gain_per_w_m", "n_eff")}, "spec": spec})
        workers = None
        for h in headers:
            try:
                hd = json.loads(h.read_text())
                workers = hd.get("workers") or workers
                t = time.mktime(time.strptime(hd["started"], "%Y-%m-%d %H:%M:%S"))
                first_t = t if first_t is None else min(first_t, t)
            except Exception:  # noqa: BLE001
                pass
        last_t = rec_path.stat().st_mtime
        s = np.array(secs, dtype=float)
        hours = (last_t - first_t) / 3600 if first_t else None
        done = status.get("done", 0)
        fail_rate = 1 - done / n if n else 0
        name = str(run_dir.relative_to(data_dir)) if run_dir != data_dir else run_dir.name
        if fail_rate > 0.05:
            finding("D210", f"{name}: {fail_rate*100:.1f} % of designs failed/timed out ({dict(codes)})")
        if len(pversions) > 1:
            finding("D211", f"{name}: records from several calibrations {dict(pversions)} - do not mix in one training set")
        g_frac = float(np.mean(guided)) if guided else None
        if g_frac is not None and g_frac < 0.8:
            finding("D212", f"{name}: only {g_frac*100:.0f} % of finished designs guide light")
        heavy = sum(v for k, v in coarsened.items() if (k or 0) >= 3)
        if done and heavy / done > 0.3:
            finding("D213", f"{name}: {heavy/done*100:.0f} % of designs needed 3x mesh coarsening (see convergence report)")
        audit_stats = {}
        for grp, rows in audits.items():
            if rows:
                arr = np.array(rows, dtype=float)
                audit_stats[grp] = {"n": len(rows), "bfs_mhz_median_max": [round(float(np.median(arr[:, 0])), 3), round(float(arr[:, 0].max()), 3)],
                                    "fwhm_pct_median_max": [round(float(np.median(arr[:, 1])), 2), round(float(arr[:, 1].max()), 2)],
                                    "gain_pct_median_max": [round(float(np.median(arr[:, 2])), 2), round(float(arr[:, 2].max()), 2)]}
        hs = audit_stats.get("high")
        if hs and (hs["fwhm_pct_median_max"][0] > 3 or hs["gain_pct_median_max"][0] > 3 or hs["bfs_mhz_median_max"][0] > 1):
            finding("D216", f"{name}: audit shows numerical error above policy on high-confidence designs {hs} -> raise solver settings")
        if done and conf.get("high", 0) / done < 0.4:
            finding("D215", f"{name}: only {conf.get('high', 0)/done*100:.0f} % of designs have high spectral confidence (FWHM/gain trustworthy)")
        if outliers:
            finding("D214", f"{name}: {len(outliers)} suspicious finished designs (outliers.jsonl)")
        tag = name.replace(os.sep, "_")
        with (out_dir / f"failures_{tag}.jsonl").open("w") as fh:
            fh.writelines(json.dumps(x) + "\n" for x in fails)
        with (out_dir / f"outliers_{tag}.jsonl").open("w") as fh:
            fh.writelines(json.dumps(x) + "\n" for x in outliers)
        runs.append({
            "run": name, "records": n, "status": dict(status), "failure_codes": dict(codes),
            # throughput from the per-design solve times (robust to pauses/restarts)
            "designs_per_hour": round(workers * 3600 / float(np.mean(s)), 1) if workers and len(s) else None, "workers": workers,
            "hours_first_start_to_last_write": round(hours, 2) if hours else None,
            "seconds_p50_p90_max": q(s, (50, 90, 100)), "families": dict(fams), "dopant_sets": dict(sets),
            "glass_params_versions": dict(pversions), "code_versions": dict(cversions),
            "wavelength_nm_p1_p50_p99": q(np.array(wl, dtype=float)), "guided_fraction": round(g_frac, 4) if g_frac is not None else None, "spectral_confidence": dict(conf), "refined": refined, "audit": audit_stats,
            "mesh_coarsened": {str(k): v for k, v in sorted(coarsened.items(), key=lambda kv: kv[0] or 0)},
            "top_warnings": warn_kinds.most_common(6),
            "bfs_ghz_p1_p50_p99": q(np.array(bfs, dtype=float)), "fwhm_mhz_p1_p50_p99": q(np.array(fwhm, dtype=float)),
            "gain_p1_p50_p99": q(np.array(gain, dtype=float)),
        })
    if not runs:
        finding("D200", f"no dataset records under {data_dir}")
    return runs


def convergence_section(out_dir: Path) -> dict[str, Any]:
    p = ROOT / "validation" / "results_station" / "convergence_report.json"
    if not p.exists():
        return {}
    shutil.copy(p, out_dir / "convergence_station.json")
    return json.loads(p.read_text()).get("stats", {})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", type=Path, default=Path(os.environ.get("SBS_DATA_DIR", ROOT / "data")))
    a = ap.parse_args()
    host = socket.gethostname()
    stamp = time.strftime("%Y%m%d_%H%M%S")
    out_dir = ROOT / "feedback" / f"FEEDBACK_{host}_{stamp}"
    out_dir.mkdir(parents=True, exist_ok=True)
    from_params = {}
    try:
        from_params = json.loads((ROOT / "calibration" / "glass_params.json").read_text())
    except Exception:  # noqa: BLE001
        pass
    report = {
        "feedback_id": f"{host}_{stamp}", "made": time.strftime("%Y-%m-%d %H:%M:%S"), "host": host, "os": platform.platform(),
        "code_version": code_version(), "glass_params_version": from_params.get("version"),
        "selftest": selftest_section(), "validation": validation_section(out_dir),
        "dataset": dataset_section(a.data_dir, out_dir), "convergence": convergence_section(out_dir),
    }
    report["findings"] = FINDINGS
    if report["selftest"].get("txt") and Path(report["selftest"]["txt"]).exists():
        shutil.copy(report["selftest"]["txt"], out_dir / "selftest.txt")
    (out_dir / "feedback.json").write_text(json.dumps(report, indent=2, default=str))

    st, va = report["selftest"], report["validation"]
    paste = [
        "===== SBS FEEDBACK (paste in chat) =====",
        f"id {report['feedback_id']} | code {report['code_version']} | glass {report['glass_params_version']}",
        f"selftest {st.get('started')} {st.get('counts')} | numbat {st.get('numbat')} | workers {st.get('recommended_workers')} | ref {st.get('designs_per_hour_reference')}/h",
        f"gpu {st.get('gpu')}",
    ]
    if va:
        paste.append(f"validation on station: {va['summary']} | max diff vs Mac {va['max_rel_diff_vs_mac']*100:.3f} %")
    for r in report["dataset"]:
        paste.append(f"dataset {r['run']}: {r['records']} rec {r['status']} codes {r['failure_codes']} | {r['designs_per_hour']}/h with {r['workers']} workers"
                     f" | guided {r['guided_fraction']} | confidence {r['spectral_confidence']} | coarsened {r['mesh_coarsened']}")
        if r.get("audit"):
            paste.append(f"   audit (strict vs dataset): {json.dumps(r['audit'])} | refined {r.get('refined')}")
        paste.append(f"   BFS {r['bfs_ghz_p1_p50_p99']} GHz | FWHM {r['fwhm_mhz_p1_p50_p99']} MHz | gain {r['gain_p1_p50_p99']} | s {r['seconds_p50_p90_max']} | params {list(r['glass_params_versions'])}")
    if report["convergence"]:
        paste.append(f"convergence {json.dumps(report['convergence'])[:400]}")
    paste += [f"finding {f}" for f in FINDINGS] or ["findings: none"]
    paste.append("===== END SBS FEEDBACK =====")
    md = ["# SBS station feedback", "", "```", *paste, "```", "", "## Self-test (not OK lines)", ""] + [f"- {x}" for x in st.get("not_ok", [])]
    if va:
        md += ["", "## Validation on the station vs the Mac", "", "| check | station | Mac | diff | status (station / Mac) |", "|---|---|---|---|---|"]
        md += [f"| {r['id']} | {r['station']} | {r['mac']} | {pct(r['rel_diff'])} | {r['status']} / {r['mac_status']} |" for r in va["rows"]]
    for r in report["dataset"]:
        md += ["", f"## Dataset {r['run']}", "", "```", json.dumps(r, indent=1, default=str), "```"]
    (out_dir / "FEEDBACK.md").write_text("\n".join(md) + "\n")
    zip_path = shutil.make_archive(str(out_dir), "zip", out_dir)
    print("\n".join(paste))
    print(f"\nFull report: {out_dir / 'FEEDBACK.md'}")
    print(f"Bring back (USB): {zip_path}")


if __name__ == "__main__":
    main()
