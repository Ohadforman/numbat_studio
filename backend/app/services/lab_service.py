from __future__ import annotations

import itertools
import multiprocessing as mp
import os
import threading
from concurrent.futures import Future, ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

# Keep numerical libraries single-threaded inside each worker. The lab gains
# parallelism from process isolation, rather than oversubscribing every core.
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

from app.config import PROJECTS_DIR
from app.numbat_adapter.adapter import NumbatAdapter
from app.numbat_adapter.workflow import run_numbat_workflow
from app.persistence.file_store import FileStore
from app.schemas.lab import LabCreateRequest, LabRecord
from app.schemas.run import RunRequest
from app.schemas.geometry import FiberGeometry
from app.schemas.simulation import SimulationConfig
from app.services.run_service import RunService
from app.utils.ids import make_id


def _worker_initializer() -> None:
    # A sweep is many independent solves. One BLAS/OpenMP thread per process
    # prevents N workers from each trying to consume every core.
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")


def _run_lab_worker(geometry: dict[str, Any], simulation: dict[str, Any], output_dir: str) -> dict[str, Any]:
    from app.schemas.geometry import FiberGeometry

    return run_numbat_workflow(NumbatAdapter(), FiberGeometry(**geometry), SimulationConfig(**simulation), Path(output_dir))


class LabService:
    def __init__(self, store: FileStore, runs: RunService) -> None:
        self.store = store
        self.runs = runs
        self._labs: dict[str, LabRecord] = {}
        self._executors: dict[str, ProcessPoolExecutor] = {}
        self._lock = threading.RLock()
        self._load_existing_labs()

    def _load_existing_labs(self) -> None:
        for path in PROJECTS_DIR.glob("*/labs/*/lab.json"):
            payload = self.store.read_json(path, default=None)
            if payload:
                self._labs[payload["id"]] = LabRecord(**payload)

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

    def create_lab(self, payload: LabCreateRequest) -> LabRecord:
        variants = self._variants(payload)
        now = datetime.now(UTC).isoformat()
        lab = LabRecord(id=make_id("lab"), project_id=payload.project_id, name=payload.name, status="queued", created_at=now, updated_at=now, max_workers=payload.max_workers, total_runs=len(variants), sweeps=payload.sweeps)
        self._write(lab)
        run_parameters: dict[str, dict[str, Any]] = {}
        for geometry, simulation, parameters in variants:
            run = self.runs.create_run(RunRequest(project_id=payload.project_id, geometry=geometry, simulation=simulation), defer_execution=True, lab_id=lab.id)
            lab.run_ids.append(run.id)
            run_parameters[run.id] = parameters
        self.store.write_json(self._path(lab).parent / "parameters.json", run_parameters)
        self._write(lab)
        self._start(lab)
        return lab

    def _start(self, lab: LabRecord) -> None:
        lab.status = "running"
        self._write(lab)
        workers = min(lab.max_workers, max(1, os.cpu_count() or 1), lab.total_runs)
        executor = ProcessPoolExecutor(max_workers=workers, mp_context=mp.get_context("spawn"), initializer=_worker_initializer)
        self._executors[lab.id] = executor
        for run_id in lab.run_ids:
            run = self.runs.mark_running(run_id)
            future = executor.submit(_run_lab_worker, run.geometry.model_dump(), run.simulation.model_dump(), run.output_dir)
            future.add_done_callback(lambda completed, current_run=run_id, current_lab=lab.id: self._finished(current_lab, current_run, completed))

    def _finished(self, lab_id: str, run_id: str, future: Future) -> None:
        with self._lock:
            lab = self.get_lab(lab_id)
            try:
                result = future.result()
                result["run_id"] = run_id
                run = self.runs.complete_deferred_run(run_id, result=result)
            except Exception as exc:
                run = self.runs.complete_deferred_run(run_id, error=str(exc))
            if run.status == "done":
                lab.completed_runs += 1
            else:
                lab.failed_runs += 1
            if lab.completed_runs + lab.failed_runs == lab.total_runs:
                self._summarize(lab)
                lab.status = "done" if not lab.failed_runs else "completed_with_errors"
                executor = self._executors.pop(lab.id, None)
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
        lab.summary = {"successful_runs": len(rows), "failed_runs": lab.failed_runs, "best_run": ranked[0] if ranked else None, "top_runs": ranked[:10], "rows": rows}
        self.store.write_json(self._path(lab).parent / "summary.json", lab.summary)
