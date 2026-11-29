from __future__ import annotations

import itertools
import multiprocessing as mp
import os
import threading
from concurrent.futures import CancelledError, Future, ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# Keep numerical libraries single-threaded inside each worker. The lab gains
# parallelism from process isolation, rather than oversubscribing every core.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

from app.config import PROJECTS_DIR
from app.persistence.file_store import FileStore
from app.schemas.lab import ConvergenceRequest, LabCreateRequest, LabRecord
from app.schemas.run import RunRequest
from app.schemas.geometry import FiberGeometry
from app.schemas.simulation import SimulationConfig
from app.services import solver_process
from app.services.run_service import RunService
from app.utils.ids import make_id


def _worker_initializer() -> None:
    # A sweep is many independent solves. One BLAS/OpenMP thread per process
    # prevents N workers from each trying to consume every core.
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")


def _run_lab_worker(geometry: dict[str, Any], simulation: dict[str, Any], output_dir: str, log_path: str | None = None) -> dict[str, Any]:
    # Output (including NumBAT's compiled code) goes to this run's own log.
    return solver_process.solve(geometry, simulation, output_dir, log_path)


def _relative_change(new: Any, old: Any) -> float | None:
    try:
        new_f, old_f = float(new), float(old)
    except (TypeError, ValueError):
        return None
    if old_f == 0:
        return None if new_f == 0 else float("inf")
    return abs(new_f - old_f) / abs(old_f)


class LabService:
    def __init__(self, store: FileStore, runs: RunService, *, executor_factory: Any | None = None, worker: Any | None = None) -> None:
        """``executor_factory`` / ``worker`` exist so tests can run labs in-process."""
        self.store = store
        self.runs = runs
        self._executor_factory = executor_factory
        self._worker = worker or _run_lab_worker
        self._futures: dict[str, list[Future]] = {}
        self._labs: dict[str, LabRecord] = {}
        self._executors: dict[str, ProcessPoolExecutor] = {}
        self._lock = threading.RLock()
        self._load_existing_labs()

    def _load_existing_labs(self) -> None:
        for path in PROJECTS_DIR.glob("*/labs/*/lab.json"):
            payload = self.store.read_json(path, default=None)
            if payload:
                lab = LabRecord(**payload)
                if lab.status in {"queued", "running"}:
                    lab.status = "interrupted"
                    lab.error = "Server stopped before this campaign finished."
                    self.store.write_json(path, lab.model_dump())
                self._labs[lab.id] = lab

    def _path(self, lab: LabRecord) -> Path:
        return PROJECTS_DIR / (lab.project_id or "scratch") / "labs" / lab.id / "lab.json"

    def _write(self, lab: LabRecord) -> LabRecord:
        lab.updated_at = datetime.now(UTC).isoformat()
        self.store.write_json(self._path(lab), lab.model_dump())
        self._labs[lab.id] = lab
        return lab

    def list_labs(self) -> list[LabRecord]:
        return sorted(self._labs.values(), key=lambda lab: lab.created_at, reverse=True)

    def get_lab(self, lab_id: str) -> LabRecord:
        if lab_id not in self._labs:
            raise FileNotFoundError(f"Lab '{lab_id}' was not found.")
        return self._labs[lab_id]

    @staticmethod
    def _variants(payload: LabCreateRequest) -> list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]]:
        sweeps = [sweep for sweep in payload.sweeps if sweep.values]
        if not sweeps:
            return [(payload.geometry.model_dump(), payload.simulation.model_dump(), {})]
        count = 1
        for sweep in sweeps:
            count *= len(sweep.values)
        if count > 5000:
            raise ValueError(f"This design expands to {count:,} runs; the Lab limit is 5,000 per sweep.")
        variants = []
        for choices in itertools.product(*(sweep.values for sweep in sweeps)):
            geometry = payload.geometry.model_dump()
            simulation = payload.simulation.model_dump()
            parameters: dict[str, Any] = {}
            for sweep, raw_value in zip(sweeps, choices, strict=True):
                value: Any = float(raw_value) if isinstance(raw_value, str) and raw_value.replace(".", "", 1).isdigit() else raw_value
                parameters[sweep.parameter] = value
                if sweep.parameter == "wavelength":
                    simulation["wavelength_nm"] = value
                elif sweep.parameter == "domain_radius":
                    simulation["domain_radius_um"] = value
                elif sweep.parameter == "em_modes":
                    simulation["em_modes"] = int(value)
                elif sweep.parameter == "acoustic_modes":
                    simulation["acoustic_modes"] = int(value)
                elif sweep.parameter in {"solve_cladding_radius", "solve_cladding_radius_um"}:
                    simulation.setdefault("advanced", {})["solve_cladding_radius_um"] = float(value)
                elif sweep.parameter == "radial_resolution":
                    simulation["mesh"]["radial_resolution"] = int(value)
                elif sweep.parameter in {"core_radius", "core_radius_um"}:
                    geometry["layers"][0]["radius_um"] = float(value)
                elif sweep.parameter.startswith("layer:"):
                    # Generic geometry axes use layer IDs, which remain stable
                    # as the user reorders layers: layer:ring:radius,
                    # layer:ring:thickness, and layer:ring:material.
                    _, layer_id, field = sweep.parameter.split(":", 2)
                    index = next((i for i, layer in enumerate(geometry["layers"]) if layer["id"] == layer_id), None)
                    if index is None:
                        raise ValueError(f"No layer with id '{layer_id}' exists for '{sweep.parameter}'.")
                    if field in {"radius", "outer_radius"}:
                        geometry["layers"][index]["radius_um"] = float(value)
                    elif field == "thickness":
                        inner_radius = float(geometry["layers"][index - 1]["radius_um"]) if index else 0.0
                        target_radius = inner_radius + float(value)
                        delta = target_radius - float(geometry["layers"][index]["radius_um"])
                        # Preserve all outer shell thicknesses when a ring's
                        # thickness changes, rather than collapsing them.
                        for outer_index in range(index, len(geometry["layers"])):
                            geometry["layers"][outer_index]["radius_um"] = float(geometry["layers"][outer_index]["radius_um"]) + delta
                    elif field == "material":
                        geometry["layers"][index]["material_id"] = str(value)
                    else:
                        raise ValueError(f"Unsupported layer field '{field}'. Use radius, thickness, or material.")
                else:
                    raise ValueError(f"Unsupported sweep parameter '{sweep.parameter}'.")
            # Fail before creating any files or workers if a point would
            # produce an invalid radial stack.
            FiberGeometry(**geometry)
            SimulationConfig(**simulation)
            variants.append((geometry, simulation, parameters))
        return variants

    def create_lab(self, payload: LabCreateRequest, *, tolerances: dict[str, float] | None = None) -> LabRecord:
        variants = self._variants(payload)
        now = datetime.now(UTC).isoformat()
        lab = LabRecord(id=make_id("lab"), project_id=payload.project_id, name=payload.name, status="queued", created_at=now, updated_at=now, max_workers=payload.max_workers, total_runs=len(variants), sweeps=payload.sweeps, kind=payload.kind)
        self._write(lab)
        run_parameters: dict[str, dict[str, Any]] = {}
        for geometry, simulation, parameters in variants:
            run = self.runs.create_run(RunRequest(project_id=payload.project_id, geometry=geometry, simulation=simulation), defer_execution=True, lab_id=lab.id)
            lab.run_ids.append(run.id)
            run_parameters[run.id] = parameters
        self.store.write_json(self._path(lab).parent / "parameters.json", run_parameters)
        if tolerances is not None:
            self.store.write_json(self._path(lab).parent / "tolerances.json", tolerances)
        self._write(lab)
        self._start(lab)
        return lab

    def create_convergence(self, payload: ConvergenceRequest) -> LabRecord:
        base = payload.simulation.mesh.radial_resolution
        resolutions = sorted({max(10, int(round(base * factor))) for factor in payload.factors})
        if len(resolutions) < 2:
            raise ValueError("Mesh factors collapse to a single resolution; use more distinct factors.")
        request = LabCreateRequest(
            project_id=payload.project_id,
            name=payload.name,
            geometry=payload.geometry,
            simulation=payload.simulation,
            sweeps=[{"parameter": "radial_resolution", "values": resolutions, "label": "Mesh radial resolution"}],
            max_workers=payload.max_workers,
            kind="convergence",
        )
        return self.create_lab(request, tolerances={"frequency": payload.frequency_tolerance, "gain": payload.gain_tolerance})

    def _start(self, lab: LabRecord) -> None:
        lab.status = "running"
        self._write(lab)
        workers = min(lab.max_workers, max(1, os.cpu_count() or 1), lab.total_runs)
        if self._executor_factory:
            executor = self._executor_factory(workers)
        else:
            executor = ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("spawn"), initializer=_worker_initializer)
        self._executors[lab.id] = executor
        futures: list[Future] = []
        self._futures[lab.id] = futures
        for run_id in lab.run_ids:
            run = self.runs.mark_running(run_id)
            future = executor.submit(self._worker, run.geometry.model_dump(), run.simulation.model_dump(), run.output_dir, run.log_path)
            futures.append(future)
            future.add_done_callback(lambda completed, current_run=run_id, current_lab=lab.id: self._finished(current_lab, current_run, completed))

    def cancel_lab(self, lab_id: str) -> LabRecord:
        with self._lock:
            lab = self.get_lab(lab_id)
            if lab.status not in {"queued", "running"}:
                return lab
            lab.status = "cancelling"
            self._write(lab)
            executor = self._executors.get(lab_id)
            futures = list(self._futures.get(lab_id, []))
        for future in futures:
            future.cancel()  # pending points never start
        if executor is not None:
            # Running points are inside worker processes; terminate them.
            processes = list(getattr(executor, "_processes", {}).values())
            executor.shutdown(wait=False, cancel_futures=True)
            for process in processes:
                if process.is_alive():
                    process.terminate()
        return self.get_lab(lab_id)

    def _finished(self, lab_id: str, run_id: str, future: Future) -> None:
        with self._lock:
            lab = self.get_lab(lab_id)
            cancelling = lab.status == "cancelling"
            try:
                result = future.result()
                result["run_id"] = run_id
                run = self.runs.complete_deferred_run(run_id, result=result)
            except CancelledError:
                run = self.runs.complete_deferred_run(run_id, cancelled=True)
            except BaseException as exc:  # noqa: BLE001 - NumBAT exits via SystemExit
                if cancelling:
                    run = self.runs.complete_deferred_run(run_id, cancelled=True)
                else:
                    message = (
                        "NumBAT aborted the solve (invalid structure or solver failure)."
                        if isinstance(exc, SystemExit)
                        else f"{type(exc).__name__}: {exc}"
                    )
                    run = self.runs.complete_deferred_run(run_id, error=message)
            if run.status == "done":
                lab.completed_runs += 1
            elif run.status == "cancelled":
                lab.cancelled_runs += 1
            else:
                lab.failed_runs += 1
            if lab.completed_runs + lab.failed_runs + lab.cancelled_runs == lab.total_runs:
                self._summarize(lab)
                if lab.status == "cancelling" or lab.cancelled_runs:
                    lab.status = "cancelled"
                else:
                    lab.status = "done" if not lab.failed_runs else "completed_with_errors"
                executor = self._executors.pop(lab.id, None)
                self._futures.pop(lab.id, None)
                if executor:
                    executor.shutdown(wait=False)
            self._write(lab)

    def _summarize(self, lab: LabRecord) -> None:
        params = self.store.read_json(self._path(lab).parent / "parameters.json", default={})
        rows = []
        for run_id in lab.run_ids:
            run = self.runs.get_run(run_id)
            if run.status != "done":
                continue
            rows.append({"run_id": run_id, **params.get(run_id, {}), **run.summary})
        ranked = sorted(rows, key=lambda row: float(row.get("peak_gain_total", 0) or 0), reverse=True)
        lab.summary = {
            "successful_runs": len(rows),
            "failed_runs": lab.failed_runs,
            "cancelled_runs": lab.cancelled_runs,
            "axes": [sweep.parameter for sweep in lab.sweeps if sweep.values],
            "best_run": ranked[0] if ranked else None,
            "top_runs": ranked[:10],
            "rows": rows,
        }
        if lab.kind == "convergence":
            tolerances = self.store.read_json(self._path(lab).parent / "tolerances.json", default={"frequency": 0.005, "gain": 0.05})
            lab.summary["convergence"] = self.assess_convergence(rows, tolerances)
        self.store.write_json(self._path(lab).parent / "summary.json", lab.summary)

    @staticmethod
    def assess_convergence(rows: list[dict[str, Any]], tolerances: dict[str, float]) -> dict[str, Any]:
        """Compare the two finest meshes; converged if both metrics changed less than tolerance."""
        ordered = sorted(rows, key=lambda row: float(row.get("radial_resolution", 0)))
        steps = []
        for coarse, fine in zip(ordered, ordered[1:]):
            steps.append(
                {
                    "from_resolution": coarse.get("radial_resolution"),
                    "to_resolution": fine.get("radial_resolution"),
                    "frequency_change": _relative_change(fine.get("dominant_acoustic_frequency_ghz"), coarse.get("dominant_acoustic_frequency_ghz")),
                    "gain_change": _relative_change(fine.get("peak_gain_total"), coarse.get("peak_gain_total")),
                }
            )
        if not steps:
            return {"status": "insufficient_data", "steps": [], "message": "Fewer than two mesh levels finished successfully.", "tolerances": tolerances}
        last = steps[-1]
        if last["frequency_change"] is None or last["gain_change"] is None:
            return {"status": "insufficient_data", "steps": steps, "message": "The runs did not report SBS gain/frequency (is NumBAT installed?).", "tolerances": tolerances}
        converged = last["frequency_change"] <= tolerances["frequency"] and last["gain_change"] <= tolerances["gain"]
        message = (
            f"Converged: between resolution {last['from_resolution']} and {last['to_resolution']} the Brillouin frequency changed "
            f"{last['frequency_change']:.2%} and peak gain {last['gain_change']:.2%}."
            if converged
            else f"Not converged: the finest step still changes frequency by {last['frequency_change']:.2%} and gain by "
            f"{last['gain_change']:.2%}. Increase radial resolution (or check mode selection) before trusting results."
        )
        return {
            "status": "converged" if converged else "not_converged",
            "recommended_resolution": last["from_resolution"] if converged else None,
            "steps": steps,
            "message": message,
            "tolerances": tolerances,
        }
