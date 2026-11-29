"""Run lifecycle: success, NumBAT sys.exit, restart recovery, cancellation, subprocess path."""
from __future__ import annotations

import json
import sys
import threading
import time

import pytest

from app.schemas.run import RunRequest
from app.services.run_service import RunService


def _wait(service, run_id, timeout=30.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        run = service.get_run(run_id)
        if run.status not in ("queued", "running"):
            return run
        time.sleep(0.02)
    raise AssertionError(f"run {run_id} still {service.get_run(run_id).status}")


def _synthetic(run):
    from app.services.solver_process import solve

    return solve(run.geometry.model_dump(), run.simulation.model_dump(), run.output_dir, None)


def test_synthetic_run_completes_and_is_flagged(services, geometry, simulation):
    svc = RunService(*services, inline_runner=_synthetic)
    run = _wait(svc, svc.create_run(RunRequest(geometry=geometry, simulation=simulation)).id)
    assert run.status == "done"
    result = json.loads(open(run.result_path).read())
    if not svc.adapter.available:
        assert result["is_synthetic"] is True
        assert "PLACEHOLDER" in result["warnings"][0]
    assert "mesh" in result


def test_numbat_sys_exit_marks_run_failed(services, geometry, simulation):
    def numbat_style_abort(run):
        print("Fatal error: Outer cylinder has total diameter larger than domain width")
        sys.exit(1)

    svc = RunService(*services, inline_runner=numbat_style_abort)
    run = _wait(svc, svc.create_run(RunRequest(geometry=geometry, simulation=simulation)).id)
    assert run.status == "failed"
    assert "NumBAT aborted" in run.error


def test_stale_runs_become_interrupted_on_restart(services, geometry, simulation):
    svc = RunService(*services)
    record = svc.create_run(RunRequest(geometry=geometry, simulation=simulation), defer_execution=True)
    restarted = RunService(*services)
    assert restarted.get_run(record.id).status == "interrupted"


def test_cancel_inline_run(services, geometry, simulation):
    started, release = threading.Event(), threading.Event()

    def slow(run):
        started.set()
        release.wait(5)
        return _synthetic(run)

    svc = RunService(*services, inline_runner=slow)
    run = svc.create_run(RunRequest(geometry=geometry, simulation=simulation))
    assert started.wait(5)
    svc.cancel(run.id)
    release.set()
    assert _wait(svc, run.id).status == "cancelled"


def test_cancel_finished_run_is_a_no_op(services, geometry, simulation):
    svc = RunService(*services, inline_runner=_synthetic)
    run = _wait(svc, svc.create_run(RunRequest(geometry=geometry, simulation=simulation)).id)
    assert svc.cancel(run.id).status == "done"


def test_run_in_spawned_process(services, geometry, simulation):
    """The real execution path: a spawned child process writes result.json."""
    svc = RunService(*services)
    run = _wait(svc, svc.create_run(RunRequest(geometry=geometry, simulation=simulation)).id, timeout=120)
    assert run.status == "done", run.error
    assert json.loads(open(run.result_path).read())["run_id"] == run.id
