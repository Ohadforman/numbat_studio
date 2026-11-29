"""Lab campaigns: sweep summaries, convergence assessment, cancellation."""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.schemas.lab import ConvergenceRequest, LabCreateRequest
from app.services.lab_service import LabService
from app.services.run_service import RunService
from app.services.solver_process import solve


def _inline_worker(geometry, simulation, output_dir, log_path=None):
    return solve(geometry, simulation, output_dir, None)


def _labs(services, worker=_inline_worker):
    runs = RunService(*services)
    return LabService(services[0], runs, executor_factory=lambda n: ThreadPoolExecutor(max_workers=n), worker=worker)


def _wait(labs, lab_id, timeout=30.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        lab = labs.get_lab(lab_id)
        if lab.status not in ("queued", "running", "cancelling"):
            return lab
        time.sleep(0.02)
    raise AssertionError(labs.get_lab(lab_id).status)


def test_sweep_summary_has_axes_and_rows(services, geometry, simulation):
    labs = _labs(services)
    lab = labs.create_lab(LabCreateRequest(geometry=geometry, simulation=simulation, sweeps=[{"parameter": "wavelength", "values": [1530, 1550, 1570]}]))
    lab = _wait(labs, lab.id)
    assert lab.status == "done"
    assert lab.summary["axes"] == ["wavelength"]
    assert sorted(row["wavelength"] for row in lab.summary["rows"]) == [1530, 1550, 1570]


def test_convergence_lab_sweeps_mesh_resolution(services, geometry, simulation):
    labs = _labs(services)
    lab = _wait(labs, labs.create_convergence(ConvergenceRequest(geometry=geometry, simulation=simulation)).id)
    assert lab.kind == "convergence"
    assert sorted(row["radial_resolution"] for row in lab.summary["rows"]) == [120, 180, 240]
    # synthetic results carry no SBS gain, so the verdict must not claim convergence
    if not labs.runs.adapter.available:
        assert lab.summary["convergence"]["status"] == "insufficient_data"


@pytest.mark.parametrize(
    ("finest", "expected"),
    [({"dominant_acoustic_frequency_ghz": 10.851, "peak_gain_total": 0.61}, "converged"),
     ({"dominant_acoustic_frequency_ghz": 10.95, "peak_gain_total": 0.80}, "not_converged")],
)
def test_assess_convergence(finest, expected):
    rows = [
        {"radial_resolution": 120, "dominant_acoustic_frequency_ghz": 10.70, "peak_gain_total": 0.40},
        {"radial_resolution": 180, "dominant_acoustic_frequency_ghz": 10.85, "peak_gain_total": 0.60},
        {"radial_resolution": 240, **finest},
    ]
    verdict = LabService.assess_convergence(rows, {"frequency": 0.005, "gain": 0.05})
    assert verdict["status"] == expected
    assert len(verdict["steps"]) == 2


def test_cancel_lab_stops_pending_points(services, geometry, simulation):
    started, release = threading.Event(), threading.Event()

    def slow_worker(*args):
        started.set()
        release.wait(5)
        return _inline_worker(*args)

    labs = _labs(services, worker=slow_worker)
    lab = labs.create_lab(LabCreateRequest(geometry=geometry, simulation=simulation, max_workers=1, sweeps=[{"parameter": "wavelength", "values": [1500, 1550, 1600, 1650]}]))
    assert started.wait(5)
    labs.cancel_lab(lab.id)
    release.set()
    lab = _wait(labs, lab.id)
    assert lab.status == "cancelled"
    assert lab.cancelled_runs >= 3
    assert lab.completed_runs + lab.failed_runs + lab.cancelled_runs == lab.total_runs
