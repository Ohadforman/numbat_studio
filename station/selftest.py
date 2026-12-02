"""Station self-test: environment, NumBAT, reference physics, CPU scaling, GPU, disk.

    python station/selftest.py                 full test (~20-40 min)
    python station/selftest.py --quick         skip the scaling sweep and combined test (~5 min)
    python station/selftest.py --gpu-only      only the GPU checks (run with the train venv)

Writes station/reports/selftest_<time>.json (everything, incl. tracebacks) and .txt, and
prints a STATION REPORT block at the end: paste that block into the chat.
Codes are explained in station/ERROR_CODES.md.
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "dataset"))
REPORTS = ROOT / "station" / "reports"
REFERENCE_DESIGNS = ROOT / "station" / "reference_designs.jsonl"
REFERENCE_EXPECTED = ROOT / "station" / "reference_expected.json"
VALIDATED_NUMBAT = ("2.1.4", "2.1.6", "2.1.7")  # 2.1.7 release reports 2.1.6 internally; API checked identical
TOL = {"bfs_mhz": 3.0, "n_eff": 3e-5, "gain_rel": 0.08, "fwhm_rel": 0.10}

RESULTS: list[dict[str, Any]] = []
FACTS: dict[str, Any] = {}


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def record(status: str, code: str, title: str, message: str = "", **details: Any) -> None:
    RESULTS.append({"status": status, "code": code, "title": title, "message": message, "details": details})
    log(f"{status:<4} {code} {title}{': ' + message if message else ''}")


def guarded(code: str, title: str) -> Callable:
    """Run a check; any unexpected exception becomes a FAIL with the traceback saved."""
    def wrap(fn: Callable) -> Callable:
        def inner(*a: Any, **k: Any) -> Any:
            try:
                return fn(*a, **k)
            except Exception as exc:  # noqa: BLE001
                record("FAIL", code, title, f"{type(exc).__name__}: {exc}", traceback=traceback.format_exc())
                return None
        return inner
    return wrap


# --------------------------------------------------------------------- 1xx environment
@guarded("E101", "Environment")
def check_environment(data_dir: Path) -> None:
    import psutil

    vm = psutil.virtual_memory()
    FACTS.update({
        "host": platform.node(), "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "python": sys.version.split()[0], "python_exe": sys.executable,
        "cpu": platform.processor() or platform.machine(),
        "cores_physical": psutil.cpu_count(logical=False), "cores_logical": psutil.cpu_count(logical=True),
        "ram_total_gb": round(vm.total / 2**30, 1), "ram_available_gb": round(vm.available / 2**30, 1),
        "ram_available_gb_start": round(vm.available / 2**30, 1),
    })
    if sys.version_info < (3, 10):
        record("FAIL", "E101", "Python version", f"{FACTS['python']} is older than 3.10")
    else:
        record("OK", "E101", "Python version", FACTS["python"])
    if vm.available < 16 * 2**30:
        record("WARN", "W104", "RAM", f"only {FACTS['ram_available_gb']} GB available")
    else:
        record("OK", "W104", "RAM", f"{FACTS['ram_available_gb']} of {FACTS['ram_total_gb']} GB available")
    data_dir.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(data_dir).free / 2**30
    FACTS["data_dir"], FACTS["data_free_gb"] = str(data_dir), round(free, 1)
    record("WARN" if free < 50 else "OK", "W105", "Disk space", f"{free:.0f} GB free on {data_dir}")


@guarded("E102", "Packages")
def check_packages() -> None:
    missing, versions = [], {}
    for name in ("numpy", "scipy", "matplotlib", "pydantic", "pandas", "pyarrow", "psutil", "pytest"):
        try:
            mod = __import__(name)
            versions[name] = getattr(mod, "__version__", "?")
        except Exception as exc:  # noqa: BLE001
            missing.append(f"{name} ({type(exc).__name__}: {exc})")
    FACTS["packages"] = versions
    if missing:
        record("FAIL", "E102", "Packages", "missing: " + "; ".join(missing))
    else:
        record("OK", "E102", "Packages", ", ".join(f"{k} {v}" for k, v in versions.items()))


@guarded("E103", "App code")
def check_app_imports() -> None:
    import app.physics.glass  # noqa: F401
    import app.physics.scalar_modes  # noqa: F401
    import app.services.solver_process  # noqa: F401
    import runner  # noqa: F401
    import sampler  # noqa: F401
    record("OK", "E103", "App code", "imports fine")


@guarded("E106", "Unit tests")
def check_unit_tests() -> None:
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=ROOT / "backend",
                          capture_output=True, text=True, timeout=900)
    import re

    tail = (proc.stdout + proc.stderr).strip().splitlines()[-15:]
    summary = next((l.strip("= ") for l in reversed(tail) if re.search(r"\d+ (passed|failed|error)", l)), tail[-1] if tail else "")
    record("OK" if proc.returncode == 0 else "FAIL", "E106", "Unit tests", summary, output_tail=tail)


# --------------------------------------------------------------------- 2xx NumBAT + physics
@guarded("E201", "Gmsh")
def check_gmsh() -> None:
    exe = os.environ.get("NUMBAT_PATH_GMSH") or shutil.which("gmsh")
    if not exe or not Path(exe).exists():
        mac = Path("/Applications/Gmsh.app/Contents/MacOS/gmsh")
        exe = str(mac) if mac.exists() else exe
    if not exe or not Path(exe).exists():
        record("FAIL", "E201", "Gmsh", "gmsh executable not found (set NUMBAT_PATH_GMSH)")
        return
    proc = subprocess.run([exe, "-version"], capture_output=True, text=True, timeout=60)
    version = (proc.stdout + proc.stderr).strip().splitlines()[-1:] or ["?"]
    if proc.returncode != 0:
        record("FAIL", "E202", "Gmsh", f"{exe} exited with {proc.returncode}", output=proc.stdout + proc.stderr)
    else:
        FACTS["gmsh"] = f"{version[0]} ({exe})"
        record("OK", "E201", "Gmsh", FACTS["gmsh"])


@guarded("E210", "NumBAT")
def check_numbat() -> bool:
    from app.numbat_adapter.adapter import NumbatAdapter

    adapter = NumbatAdapter()
    status = adapter.status
    FACTS["numbat"] = status
    if not adapter.available:
        detail = status.get("detail", "")
        code = "E211" if any(k in detail.lower() for k in ("dll", "nb_fortran", "specified module")) else ("E212" if "git" in detail.lower() else "E210")
        record("FAIL", code, "NumBAT import", detail)
        return False
    record("OK", "E210", "NumBAT import", f"version {status.get('version')} from {status.get('backend_dir')}")
    if status.get("version") and status["version"] not in VALIDATED_NUMBAT:
        record("WARN", "W212", "NumBAT version", f"{status['version']} (validated on the Mac: {VALIDATED_NUMBAT}); see E231 for the numbers")
    return True


@guarded("E220", "Physics model")
def check_physics() -> None:
    from app.physics.glass import Glass, load_params
    from app.physics.scalar_modes import estimate

    params = load_params()
    core, clad = Glass({"GeO2": 3.0}).properties(1320, params), Glass({}).properties(1320, params)
    t0 = time.time()
    est = estimate([4.5, 22.5], [core["n"], clad["n"]], [core["v_l"], clad["v_l"]], [core["rho"], clad["rho"]], 1320)
    ms = (time.time() - t0) * 1e3
    bfs = est["bfs_hz"] * 1e-9
    FACTS["glass_params"] = params.get("version")
    ok = abs(bfs - 12.9457) < 0.005  # Mac value with the current glass calibration (v3), 3 wt% GeO2 fibre
    record("OK" if ok else "FAIL", "E220", "Physics model", f"glass {params.get('version')}, 1-D estimate {bfs:.4f} GHz (expect ~12.9457) in {ms:.0f} ms")


def _load_reference() -> tuple[list[dict], dict]:
    specs = [json.loads(l) for l in REFERENCE_DESIGNS.read_text().splitlines() if l.strip()]
    expected = json.loads(REFERENCE_EXPECTED.read_text()) if REFERENCE_EXPECTED.exists() else {}
    return specs, expected


@guarded("E230", "Reference solves")
def check_reference(work: Path) -> None:
    from app.physics.glass import load_params
    from runner import run_one

    specs, expected = _load_reference()
    params = load_params()
    timings = []
    for spec in specs:
        rec = run_one(spec, params, work, timeout_s=3600)
        timings.append(rec.get("seconds"))
        if rec["status"] != "done":
            record("FAIL", "E230", f"Reference {spec['id']}", f"{rec.get('error_code')} {rec.get('error')}", log_tail=rec.get("log_tail"))
            continue
        out = rec["outputs"]
        exp = (expected.get("designs") or {}).get(spec["id"])
        summary = f"BFS {out['bfs_ghz']:.4f} GHz, gain {out['peak_gain_per_w_m']:.4g}, FWHM {out['fwhm_mhz']} MHz, n_eff {out['n_eff']:.6f}, {rec['seconds']:.0f} s"
        if not exp:
            record("WARN", "E231", f"Reference {spec['id']}", summary + " (no Mac reference to compare)", outputs=out)
            continue
        dev = {
            "bfs_mhz": abs(out["bfs_ghz"] - exp["bfs_ghz"]) * 1e3,
            "n_eff": abs(out["n_eff"] - exp["n_eff"]),
            "gain_rel": abs(out["peak_gain_per_w_m"] / exp["peak_gain_per_w_m"] - 1),
            "fwhm_rel": abs(out["fwhm_mhz"] / exp["fwhm_mhz"] - 1) if out.get("fwhm_mhz") and exp.get("fwhm_mhz") else 0.0,
        }
        bad = {k: round(v, 6) for k, v in dev.items() if v > TOL[k]}
        if bad:
            record("FAIL", "E231", f"Reference {spec['id']}", summary + f" | outside tolerance: {bad}", deviations=dev, expected=exp, outputs=out)
        else:
            record("OK", "E231", f"Reference {spec['id']}", summary + f" | matches Mac (dBFS {dev['bfs_mhz']:.2f} MHz, dgain {dev['gain_rel']:.1%})")
        mac_s = exp.get("seconds")
        if mac_s and rec["seconds"] > 2.0 * mac_s:
            record("WARN", "W232", f"Speed {spec['id']}", f"{rec['seconds']:.0f} s vs {mac_s:.0f} s on the Mac (1 worker)")
    FACTS["reference_seconds"] = timings


# --------------------------------------------------------------------- 3xx CPU scaling
def _run_parallel(spec: dict, n: int, work: Path) -> dict[str, Any]:
    """Run n copies of one design at once; return wall time, failures, peak memory."""
    import psutil

    from app.physics.glass import load_params
    from runner import run_one

    params = load_params()
    me = psutil.Process()
    peak = {"rss": 0}
    stop = threading.Event()

    def sampler_thread() -> None:
        while not stop.is_set():
            try:
                total = sum(c.memory_info().rss for c in me.children(recursive=True))
                peak["rss"] = max(peak["rss"], total)
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.5)

    t = threading.Thread(target=sampler_thread, daemon=True)
    t.start()
    results: list[dict] = []
    lock = threading.Lock()

    def one(i: int) -> None:
        s = dict(spec, id=f"{spec['id']}-w{n}-{i}")
        r = run_one(s, params, work, timeout_s=3600)
        with lock:
            results.append(r)

    t0 = time.time()
    threads = [threading.Thread(target=one, args=(i,)) for i in range(n)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    wall = time.time() - t0
    stop.set()
    failed = [r for r in results if r["status"] != "done"]
    return {"workers": n, "wall_s": round(wall, 1), "designs_per_hour": round(n / wall * 3600, 1),
            "failed": len(failed), "failure_codes": [r.get("error_code") for r in failed],
            "peak_rss_gb": round(peak["rss"] / 2**30, 2), "rss_per_worker_gb": round(peak["rss"] / 2**30 / n, 2)}


@guarded("E301", "CPU scaling")
def check_scaling(work: Path, max_workers: int | None) -> None:
    import psutil

    specs, _ = _load_reference()
    spec = specs[0]
    logical = psutil.cpu_count(logical=True) or 2
    top = min(max_workers or logical, logical)
    steps = sorted({1, max(2, top // 4), max(2, top // 2), max(2, (3 * top) // 4), max(2, top - 2), top})
    table = []
    for n in steps:
        log(f"scaling: {n} parallel solves ...")
        row = _run_parallel(spec, n, work)
        table.append(row)
        log(f"scaling: {row}")
        if row["failed"]:
            record("FAIL", "E301", f"Parallel x{n}", f"{row['failed']} of {n} failed: {row['failure_codes']}", row=row)
    FACTS["scaling"] = table
    best = max(table, key=lambda r: r["designs_per_hour"])
    # memory model: peak RSS = base + per_worker * n (least squares over the sweep)
    import numpy as np

    ns = np.array([r["workers"] for r in table], dtype=float)
    rss = np.array([r["peak_rss_gb"] for r in table], dtype=float)
    if len(ns) >= 2 and np.ptp(ns) > 0:
        per_worker, base = np.polyfit(ns, rss, 1)
    else:
        per_worker, base = rss[0], 0.0
    per_worker = max(float(per_worker), 0.3)
    budget = FACTS.get("ram_available_gb_start", psutil.virtual_memory().available / 2**30) * 0.85
    # random designs can need up to ~2x the reference design's memory (node budget)
    ram_cap = int(max(1, (budget - max(base, 0.0)) / (per_worker * 2.0)))
    rec_workers = min(best["workers"], ram_cap)
    FACTS["memory_model_gb"] = {"base": round(float(base), 2), "per_worker": round(per_worker, 2)}
    FACTS["recommended_workers"] = rec_workers
    FACTS["expected_designs_per_hour_reference"] = best["designs_per_hour"]
    if rec_workers < best["workers"]:
        record("WARN", "W302", "Worker count", f"fastest at {best['workers']} but RAM allows ~{ram_cap}; use --workers {rec_workers}")
    lines = "; ".join(f"{r['workers']}w {r['designs_per_hour']}/h" for r in table)
    record("OK", "E301", "CPU scaling", f"{lines} -> use --workers {rec_workers}", table=table)


# --------------------------------------------------------------------- 4xx GPU
def gpu_checks(train_seconds: float = 20.0) -> dict[str, Any] | None:
    try:
        import torch
    except Exception as exc:  # noqa: BLE001
        record("FAIL", "E401", "PyTorch", f"not importable in {sys.executable}: {exc}")
        return None
    info: dict[str, Any] = {"torch": torch.__version__, "cuda_build": torch.version.cuda}
    if not torch.cuda.is_available():
        record("FAIL", "E402", "CUDA", f"torch {torch.__version__} (CUDA build {torch.version.cuda}) sees no GPU: driver missing/old?")
        return info
    dev = torch.device("cuda:0")
    props = torch.cuda.get_device_properties(0)
    cap = torch.cuda.get_device_capability(0)
    arch = f"sm_{cap[0]}{cap[1]}"
    info.update({"gpu": props.name, "vram_gb": round(props.total_memory / 2**30, 1), "capability": arch, "arch_list": torch.cuda.get_arch_list()})
    if arch not in info["arch_list"] and f"compute_{cap[0]}{cap[1]}" not in " ".join(info["arch_list"]):
        record("FAIL", "E403", "GPU architecture", f"{props.name} is {arch}; this PyTorch supports {info['arch_list']}")
        return info
    record("OK", "E402", "CUDA", f"{props.name}, {info['vram_gb']} GB, {arch}, torch {torch.__version__} / CUDA {torch.version.cuda}")
    free, total = torch.cuda.mem_get_info()
    if free < 8 * 2**30:
        record("WARN", "W406", "GPU memory", f"only {free / 2**30:.1f} GB free of {total / 2**30:.1f}")
    # correctness
    a = torch.randn(512, 512, dtype=torch.float64)
    b = torch.randn(512, 512, dtype=torch.float64)
    err = (torch.matmul(a.to(dev), b.to(dev)).cpu() - a @ b).abs().max().item()
    if err > 1e-8:
        record("FAIL", "E404", "GPU math", f"fp64 matmul differs from CPU by {err:.2e}")
        return info
    # throughput
    for dtype, label in ((torch.float32, "fp32"), (torch.bfloat16, "bf16")):
        x = torch.randn(4096, 4096, device=dev, dtype=dtype)
        y = torch.randn(4096, 4096, device=dev, dtype=dtype)
        for _ in range(3):
            torch.matmul(x, y)
        torch.cuda.synchronize()
        t0 = time.time(); n = 20
        for _ in range(n):
            torch.matmul(x, y)
        torch.cuda.synchronize()
        info[f"tflops_{label}"] = round(2 * 4096**3 * n / (time.time() - t0) / 1e12, 1)
    record("OK", "E404", "GPU math", f"correct; {info['tflops_fp32']} TFLOPS fp32, {info['tflops_bf16']} TFLOPS bf16")
    # training benchmark: surrogate-sized MLP on random data
    try:
        torch.manual_seed(0)
        model = torch.nn.Sequential(torch.nn.Linear(640, 1024), torch.nn.GELU(), torch.nn.Linear(1024, 1024), torch.nn.GELU(),
                                    torch.nn.Linear(1024, 1024), torch.nn.GELU(), torch.nn.Linear(1024, 264)).to(dev)
        opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
        xs = torch.randn(200_000, 640, device=dev)
        ys = torch.randn(200_000, 264, device=dev)
        torch.cuda.reset_peak_memory_stats()
        steps, t0 = 0, time.time()
        while time.time() - t0 < train_seconds:
            idx = torch.randint(0, xs.shape[0], (4096,), device=dev)
            with torch.autocast("cuda", dtype=torch.bfloat16):
                loss = torch.nn.functional.mse_loss(model(xs[idx]), ys[idx])
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            steps += 1
        torch.cuda.synchronize()
        rate = steps * 4096 / (time.time() - t0)
        info["train_samples_per_s"] = round(rate)
        info["train_peak_mem_gb"] = round(torch.cuda.max_memory_allocated() / 2**30, 2)
        record("OK", "E405", "GPU training", f"{rate:,.0f} samples/s (MLP 640->3x1024->264, bf16), peak {info['train_peak_mem_gb']} GB")
    except Exception as exc:  # noqa: BLE001
        record("FAIL", "E405", "GPU training", f"{type(exc).__name__}: {exc}", traceback=traceback.format_exc())
    FACTS["gpu"] = info
    return info


def find_train_python() -> str | None:
    env = os.environ.get("SBS_TRAIN_PYTHON")
    if env and Path(env).exists():
        return env
    for candidate in (Path("C:/SBS/venv-train/Scripts/python.exe"), ROOT.parent / "venv-train" / "Scripts" / "python.exe"):
        if candidate.exists():
            return str(candidate)
    try:
        import torch  # noqa: F401
        return sys.executable
    except Exception:  # noqa: BLE001
        return None


def check_gpu_via_train_env(seconds: float = 20.0) -> dict | None:
    py = find_train_python()
    if py is None:
        record("FAIL", "E401", "PyTorch", "no train venv found (C:\\SBS\\venv-train) and torch not in this Python")
        return None
    if py == sys.executable:
        return gpu_checks(seconds)
    out = Path(tempfile.mkdtemp()) / "gpu.json"
    proc = subprocess.run([py, str(Path(__file__)), "--gpu-only", "--gpu-json", str(out), "--gpu-seconds", str(seconds)],
                          capture_output=True, text=True, timeout=1800)
    print(proc.stdout[-4000:], flush=True)
    if out.exists():
        data = json.loads(out.read_text())
        RESULTS.extend(data["results"])
        FACTS["gpu"] = data["facts"].get("gpu")
        return FACTS["gpu"]
    record("FAIL", "E405", "GPU test", f"train venv run failed (exit {proc.returncode})", output=(proc.stdout + proc.stderr)[-3000:])
    return None


@guarded("E502", "CPU+GPU together")
def check_combined(work: Path) -> None:
    import psutil

    specs, _ = _load_reference()
    n = max(2, min(FACTS.get("recommended_workers") or (psutil.cpu_count(logical=True) or 4) - 2, 16))
    log(f"combined: {n} CPU solves alone ...")
    alone = _run_parallel(specs[0], n, work)
    py = find_train_python()
    if py is None:
        record("SKIP", "W501", "CPU+GPU together", "no GPU environment")
        return
    log(f"combined: {n} CPU solves while the GPU trains ...")
    gpu_proc = subprocess.Popen([py, str(Path(__file__)), "--gpu-only", "--gpu-seconds", str(int(alone["wall_s"] * 1.5) + 30)],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(15)
    together = _run_parallel(specs[0], n, work)
    gpu_proc.wait(timeout=3600)
    slow = together["wall_s"] / alone["wall_s"] - 1
    FACTS["combined"] = {"alone": alone, "with_gpu_training": together, "slowdown": round(slow, 3)}
    if together["failed"]:
        record("FAIL", "E502", "CPU+GPU together", f"{together['failed']} solves failed while training: {together['failure_codes']}")
    elif slow > 0.20:
        record("WARN", "W501", "CPU+GPU together", f"GPU training slowed CPU solves by {slow:.0%}: run with --workers {max(1, n - 2)} while training")
    else:
        record("OK", "W501", "CPU+GPU together", f"CPU solves {slow:+.0%} while the GPU trains")


# --------------------------------------------------------------------- 6xx disk
@guarded("E602", "Disk")
def check_disk(data_dir: Path) -> None:
    probe = data_dir / "_selftest_probe.bin"
    block = os.urandom(8 * 2**20)
    t0 = time.time()
    with probe.open("wb") as fh:
        for _ in range(64):  # 512 MB
            fh.write(block)
        fh.flush()
        os.fsync(fh.fileno())
    mbps = 512 / (time.time() - t0)
    probe.unlink()
    FACTS["disk_write_mb_s"] = round(mbps)
    record("WARN" if mbps < 100 else "OK", "W601", "Disk write", f"{mbps:.0f} MB/s on {data_dir}")


# --------------------------------------------------------------------- report
def write_report(started: float) -> Path:
    REPORTS.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    version = (ROOT / "VERSION.txt").read_text().strip() if (ROOT / "VERSION.txt").exists() else "dev"
    payload = {"version": version, "started": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(started)),
               "duration_min": round((time.time() - started) / 60, 1), "facts": FACTS, "results": RESULTS}
    json_path = REPORTS / f"selftest_{stamp}.json"
    json_path.write_text(json.dumps(payload, indent=2, default=str))
    counts = {s: sum(r["status"] == s for r in RESULTS) for s in ("OK", "WARN", "FAIL", "SKIP")}
    g = FACTS.get("gpu") or {}
    lines = [
        "===== STATION REPORT (copy from here) =====",
        f"bundle {version} | {payload['started']} | {payload['duration_min']} min",
        f"host {FACTS.get('host')} | {FACTS.get('os')}",
        f"python {FACTS.get('python')} | cores {FACTS.get('cores_physical')}/{FACTS.get('cores_logical')} | RAM {FACTS.get('ram_available_gb')}/{FACTS.get('ram_total_gb')} GB",
        f"numbat {(FACTS.get('numbat') or {}).get('version')} | gmsh {FACTS.get('gmsh')} | glass {FACTS.get('glass_params')}",
        f"gpu {g.get('gpu')} {g.get('vram_gb')} GB {g.get('capability')} | torch {g.get('torch')} | {g.get('tflops_bf16')} TFLOPS bf16 | train {g.get('train_samples_per_s')}/s",
        f"recommended --workers {FACTS.get('recommended_workers')} | reference {FACTS.get('expected_designs_per_hour_reference')} designs/h | mem {FACTS.get('memory_model_gb')} | disk {FACTS.get('disk_write_mb_s')} MB/s",
        "scaling: " + "; ".join(f"{r['workers']}w {r['designs_per_hour']}/h {r['rss_per_worker_gb']}GB" for r in (FACTS.get("scaling") or [])),
        f"summary: {counts}",
    ]
    for r in RESULTS:
        if r["status"] != "OK":
            lines.append(f"{r['status']} {r['code']} {r['title']}: {r['message'][:300]}")
    lines.append("===== END STATION REPORT =====")
    text = "\n".join(lines)
    (REPORTS / f"selftest_{stamp}.txt").write_text(text + "\n\nAll checks:\n" + "\n".join(
        f"{r['status']:<4} {r['code']} {r['title']}: {r['message']}" for r in RESULTS))
    print("\n" + text, flush=True)
    print(f"\nFull report: {json_path}", flush=True)
    return json_path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--data-dir", type=Path, default=Path(os.environ.get("SBS_DATA_DIR", str(ROOT / "data"))))
    ap.add_argument("--max-workers", type=int, default=None)
    ap.add_argument("--skip-gpu", action="store_true")
    ap.add_argument("--gpu-only", action="store_true")
    ap.add_argument("--gpu-json", type=Path)
    ap.add_argument("--gpu-seconds", type=float, default=20.0)
    a = ap.parse_args()

    if a.gpu_only:
        gpu_checks(a.gpu_seconds)
        if a.gpu_json:
            a.gpu_json.write_text(json.dumps({"results": RESULTS, "facts": FACTS}, default=str))
        return

    started = time.time()
    work = Path(tempfile.mkdtemp(prefix="sbs_selftest_"))
    log(f"Self-test started; scratch {work}")
    check_environment(a.data_dir)
    check_packages()
    check_app_imports()
    check_unit_tests()
    check_gmsh()
    numbat_ok = check_numbat()
    check_physics()
    if numbat_ok:
        check_reference(work)
        if not a.quick:
            check_scaling(work, a.max_workers)
    else:
        record("SKIP", "E230", "Reference solves", "NumBAT not available")
    if not a.skip_gpu:
        check_gpu_via_train_env(a.gpu_seconds)
        if numbat_ok and not a.quick:
            check_combined(work)
    check_disk(a.data_dir)
    shutil.rmtree(work, ignore_errors=True)
    write_report(started)


if __name__ == "__main__":
    main()
