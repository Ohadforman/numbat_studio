"""Run one NumBAT solve in an isolated OS process.

Why a separate process:
* NumBAT keeps process-wide singletons (output dir/prefix, material library),
  so two solves in one process interfere with each other.
* NumBAT reports fatal problems with ``sys.exit(1)``.
* A Fortran eigen-solve cannot be interrupted from a Python thread, but a
  process can be terminated -- this is what makes "Cancel" possible.
* Redirecting file descriptors 1/2 inside the child also captures output
  printed by the compiled Fortran/C code, which ``contextlib.redirect_stdout``
  cannot see.
"""
from __future__ import annotations

import json
import os
import sys
import traceback
from pathlib import Path
from typing import Any


def _redirect_fds_to(log_path: str) -> None:
    Path(log_path).parent.mkdir(parents=True, exist_ok=True)
    sys.stdout.flush()
    sys.stderr.flush()
    fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    os.dup2(fd, 1)
    os.dup2(fd, 2)
    os.close(fd)
    sys.stdout = os.fdopen(1, "w", buffering=1, encoding="utf-8", closefd=False)
    sys.stderr = os.fdopen(2, "w", buffering=1, encoding="utf-8", closefd=False)


def solve(geometry: dict[str, Any], simulation: dict[str, Any], output_dir: str, log_path: str | None = None) -> dict[str, Any]:
    """Entry point executed inside the child process. Returns the result dict."""
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    if log_path:
        _redirect_fds_to(log_path)

    from app.numbat_adapter.adapter import NumbatAdapter
    from app.numbat_adapter.workflow import run_numbat_workflow
    from app.schemas.geometry import FiberGeometry
    from app.schemas.simulation import SimulationConfig

    try:
        return run_numbat_workflow(NumbatAdapter(), FiberGeometry(**geometry), SimulationConfig(**simulation), Path(output_dir))
    except SystemExit as exc:
        # Turn NumBAT's sys.exit into an ordinary, picklable error.
        raise RuntimeError("NumBAT aborted the solve (see the run log for the problem it reported).") from exc
    finally:
        sys.stdout.flush()
        sys.stderr.flush()


def child_main(geometry: dict[str, Any], simulation: dict[str, Any], output_dir: str, log_path: str, result_path: str, error_path: str) -> None:
    """multiprocessing.Process target for single runs: writes result or error JSON."""
    try:
        result = solve(geometry, simulation, output_dir, log_path)
        Path(result_path).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    except BaseException as exc:  # noqa: BLE001
        traceback.print_exc()
        Path(error_path).write_text(json.dumps({"error": f"{type(exc).__name__}: {exc}" if not isinstance(exc, RuntimeError) else str(exc)}), encoding="utf-8")
        sys.stdout.flush()
        os._exit(1)
