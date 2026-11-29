from __future__ import annotations

import json
import multiprocessing as mp
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

from app.config import PROJECTS_DIR, RUN_LOG_NAME, RUN_RESULT_NAME, RUN_SCRIPT_NAME
from app.numbat_adapter.adapter import NumbatAdapter
from app.persistence.file_store import FileStore
from app.schemas.run import RunRecord, RunRequest
from app.services import solver_process
from app.services.export_service import ExportService
from app.services.project_service import ProjectService
from app.utils.ids import make_id

ACTIVE_STATES = {"queued", "running"}
ERROR_FILE_NAME = "error.json"

# A runner takes (run) and returns the result dict, raising on failure.
InlineRunner = Callable[[RunRecord], dict[str, Any]]


def _now() -> str:
    return datetime.now(UTC).isoformat()


class RunService:
    def __init__(self, store: FileStore, exporter: ExportService, project_service: ProjectService, *, inline_runner: InlineRunner | None = None) -> None:
        """
        Single runs execute in their own spawned OS process (see
        solver_process). ``inline_runner`` replaces that with an in-process
        callable and exists for tests only.
        """
        self.store = store
        self.exporter = exporter
        self.project_service = project_service
        self.adapter = NumbatAdapter()
        self._inline_runner = inline_runner
        self._lock = threading.RLock()
        self._runs: dict[str, RunRecord] = {}
        self._processes: dict[str, mp.process.BaseProcess] = {}
        self._cancel_requested: set[str] = set()
        self._load_existing_runs()

    # ------------------------------------------------------------------ store
    def _load_existing_runs(self) -> None:
        for path in PROJECTS_DIR.glob("*/runs/*/run.json"):
            payload = self.store.read_json(path, default=None)
            if not payload:
                continue
            record = RunRecord(**payload)
            # A run left "queued"/"running" on disk belongs to a server
            # process that no longer exists; it will never finish.
            if record.status in ACTIVE_STATES:
                record.status = "interrupted"
                record.error = record.error or "Server stopped before this run finished."
                record.updated_at = _now()
                self.store.write_json(path, record.model_dump())
            self._runs[record.id] = record

    def _write_run(self, run: RunRecord) -> RunRecord:
        run.updated_at = _now()
        self.store.write_json(Path(run.output_dir) / "run.json", run.model_dump())
        self._runs[run.id] = run
        return run

    def _log(self, run: RunRecord, message: str) -> None:
        self.store.append_line(Path(run.log_path), message)

    def list_runs(self) -> list[RunRecord]:
        return sorted(self._runs.values(), key=lambda item: item.created_at, reverse=True)

    def get_run(self, run_id: str) -> RunRecord:
        if run_id not in self._runs:
            raise FileNotFoundError(f"Run '{run_id}' was not found.")
        return self._runs[run_id]

    # --------------------------------------------------------------- creation
    def create_run(self, payload: RunRequest, *, defer_execution: bool = False, lab_id: str | None = None) -> RunRecord:
        now = _now()
        run_id = make_id("run")
        project_dir = PROJECTS_DIR / (payload.project_id or "scratch") / "runs" / run_id
        script_path = project_dir / RUN_SCRIPT_NAME
        self.exporter.write_script(script_path, payload.geometry, payload.simulation)
        record = RunRecord(
            id=run_id,
            project_id=payload.project_id,
            status="queued" if not payload.preview_only else "preview",
            created_at=now,
            updated_at=now,
            project_name=payload.simulation.project_name,
            output_dir=str(project_dir),
            script_path=str(script_path),
            log_path=str(project_dir / RUN_LOG_NAME),
            result_path=None if payload.preview_only else str(project_dir / RUN_RESULT_NAME),
            geometry=payload.geometry,
            simulation=payload.simulation,
            summary={},
            lab_id=lab_id,
        )
        with self._lock:
            self._write_run(record)
        if payload.project_id:
            self.project_service.add_run(payload.project_id, run_id)
        if not payload.preview_only and not defer_execution:
            threading.Thread(target=self._execute_run, args=(run_id,), daemon=True).start()
        return record

    def rerun(self, run_id: str) -> RunRecord:
        previous = self.get_run(run_id)
        return self.create_run(RunRequest(project_id=previous.project_id, geometry=previous.geometry, simulation=previous.simulation))

    # ------------------------------------------------------- lab integration
    def mark_running(self, run_id: str) -> RunRecord:
        with self._lock:
            run = self.get_run(run_id)
            run.status = "running"
            self._write_run(run)
            self._log(run, f"[{run.updated_at}] Lab worker started (process-isolated NumBAT solve)")
            return run

    def complete_deferred_run(self, run_id: str, result: dict | None = None, error: str | None = None, *, cancelled: bool = False) -> RunRecord:
        with self._lock:
            run = self.get_run(run_id)
            if cancelled:
                run.status = "cancelled"
                run.error = "Cancelled by user."
                self._log(run, "Lab run cancelled")
            elif error:
                run.status = "failed"
                run.error = error
                self._log(run, f"Lab run failed: {error}")
            else:
                result = result or {}
                self.store.write_json(Path(run.result_path or ""), result)
                run.status = "done"
                run.summary = result.get("summary", {})
                self._log(run, "Lab run completed successfully")
            return self._write_run(run)

    # -------------------------------------------------------------- execution
    def _execute_run(self, run_id: str) -> None:
        with self._lock:
            run = self.get_run(run_id)
            if run_id in self._cancel_requested:
                return
            run.status = "running"
            self._write_run(run)
            self._log(run, f"[{run.updated_at}] Preparing circular fiber workflow")
            self._log(run, f"NumBAT status: {self.adapter.status}")

        result: dict[str, Any] | None = None
        error: str | None = None
        try:
            result = self._inline_runner(run) if self._inline_runner else self._run_in_process(run)
        except BaseException as exc:  # noqa: BLE001 - NumBAT may sys.exit
            error = "NumBAT aborted the solve (see run log for the reported problem)." if isinstance(exc, SystemExit) else f"{type(exc).__name__}: {exc}"

        with self._lock:
            self._processes.pop(run_id, None)
            if run_id in self._cancel_requested:
                self._cancel_requested.discard(run_id)
                run.status = "cancelled"
                run.error = "Cancelled by user."
                self._log(run, "Run cancelled by user")
            elif error is not None or result is None:
                run.status = "failed"
                run.error = error or "Solver produced no result."
                self._log(run, f"Run failed: {run.error}")
            else:
                result["run_id"] = run.id
                self.store.write_json(Path(run.result_path or ""), result)
                run.status = "done"
                run.summary = result.get("summary", {})
                self._log(run, "Run completed successfully")
            self._write_run(run)

    def _run_in_process(self, run: RunRecord) -> dict[str, Any]:
        output_dir = Path(run.output_dir)
        result_path = output_dir / RUN_RESULT_NAME
        error_path = output_dir / ERROR_FILE_NAME
        for stale in (result_path, error_path):
            stale.unlink(missing_ok=True)
        process = mp.get_context("spawn").Process(
            target=solver_process.child_main,
            args=(run.geometry.model_dump(), run.simulation.model_dump(), str(output_dir), run.log_path, str(result_path), str(error_path)),
            daemon=True,
        )
        with self._lock:
            self._processes[run.id] = process
        process.start()
        process.join()
        if error_path.exists():
            raise RuntimeError(json.loads(error_path.read_text(encoding="utf-8")).get("error", "Solver failed."))
        if process.exitcode != 0 or not result_path.exists():
            raise RuntimeError(f"Solver process exited with code {process.exitcode}.")
        return json.loads(result_path.read_text(encoding="utf-8"))

    def cancel(self, run_id: str) -> RunRecord:
        with self._lock:
            run = self.get_run(run_id)
            if run.lab_id:
                raise ValueError("This run belongs to a Lab campaign; cancel the campaign instead.")
            if run.status not in ACTIVE_STATES:
                return run
            self._cancel_requested.add(run_id)
            process = self._processes.get(run_id)
            self._log(run, "Cancellation requested")
        if process is not None and process.is_alive():
            process.terminate()
            process.join(timeout=5)
            if process.is_alive():
                process.kill()
        return self.get_run(run_id)
