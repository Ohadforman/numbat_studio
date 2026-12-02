"""Unattended station run: self-test -> validation -> pilot dataset -> feedback report.

Started by station\\run_overnight.bat. Every step's output goes to the screen and to
%SBS_DATA_DIR%\\overnight_<time>.log. A failing step never stops the next ones, except:
no dataset run if NumBAT does not work. In the morning run nothing: just copy the
SBS FEEDBACK block at the end (or bring feedback\\FEEDBACK_*.zip).
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
DATA = Path(os.environ.get("SBS_DATA_DIR", str(ROOT / "data")))
DATA.mkdir(parents=True, exist_ok=True)
LOG = DATA / f"overnight_{time.strftime('%Y%m%d_%H%M%S')}.log"
SEED, COUNT = 1, 500  # pilot: realistic fibre classes, validated dopants
summary: list[str] = []


def log(msg: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def run(title: str, args: list[str], env_extra: dict | None = None) -> int:
    log(f"===== {title} =====")
    env = dict(os.environ, **(env_extra or {}))
    t0 = time.time()
    with open(LOG, "a", encoding="utf-8") as fh:
        proc = subprocess.Popen([PY, *args], cwd=ROOT, env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        for line in proc.stdout:  # type: ignore[union-attr]
            print(line, end="", flush=True)
            fh.write(line)
        code = proc.wait()
    minutes = (time.time() - t0) / 60
    result = f"{title}: exit {code}, {minutes:.0f} min"
    log(result)
    summary.append(result)
    return code


def latest_selftest() -> dict:
    files = sorted(glob.glob(str(ROOT / "station" / "reports" / "selftest_*.json")))
    if not files:
        return {}
    try:
        return json.loads(Path(files[-1]).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def keep_awake() -> None:
    """Stop Windows from sleeping while this script runs (no power settings are changed)."""
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED


def main() -> None:
    keep_awake()
    log(f"Overnight run started. Log: {LOG}")
    run("1. self-test", ["station/selftest.py", "--data-dir", str(DATA)])
    report = latest_selftest()
    facts, results = report.get("facts", {}), report.get("results", [])
    numbat_ok = any(r.get("code") == "E210" and r.get("status") == "OK" for r in results)
    workers = facts.get("recommended_workers") or max(2, (os.cpu_count() or 4) - 4)
    workers = int(max(2, min(int(workers), 16)))
    log(f"NumBAT works: {numbat_ok} | workers: {workers}")

    if numbat_ok:
        val_env = {"SBS_RESULTS_DIR": str(ROOT / "validation" / "results_station")}
        run("2. validation vs papers", ["validation/run_validation.py", str(workers)], val_env)
        run("3. convergence study", ["validation/convergence_study.py", str(workers)], val_env)
        specs = DATA / f"specs_s{SEED}_{COUNT}.jsonl"
        if not specs.exists():
            run("4a. sample pilot designs", ["dataset/sampler.py", "--seed", str(SEED), "--count", str(COUNT), "--out", str(specs)])
        run(f"4b. pilot dataset ({COUNT} designs, resumes if stopped)",
            ["dataset/runner.py", "--specs", str(specs), "--out", str(DATA / f"run_s{SEED}"),
             "--workers", str(workers), "--timeout", "3600"])
    else:
        log("NumBAT is not working: validation and dataset skipped (see the self-test report).")
        summary.append("2-4 skipped: NumBAT not working")

    run("5. feedback report", ["station/make_feedback.py", "--data-dir", str(DATA)])
    log("===== OVERNIGHT SUMMARY =====")
    for s in summary:
        log("  " + s)
    log(f"Full log: {LOG}")
    log("Copy the SBS FEEDBACK block above into the chat (or bring feedback\\FEEDBACK_*.zip).")


if __name__ == "__main__":
    main()
