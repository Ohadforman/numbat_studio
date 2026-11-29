from __future__ import annotations

import threading
import time
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, UTC
from pathlib import Path

from app.config import PROJECTS_DIR, RUN_LOG_NAME, RUN_RESULT_NAME, RUN_SCRIPT_NAME
from app.numbat_adapter.adapter import NumbatAdapter
from app.numbat_adapter.workflow import run_numbat_workflow
from app.persistence.file_store import FileStore
from app.schemas.run import RunRecord, RunRequest
from app.services.export_service import ExportService
from app.services.project_service import ProjectService
from app.utils.ids import make_id


class RunService:
    def __init__(self, store: FileStore, exporter: ExportService, project_service: ProjectService) -> None:
        self.store = store
        self.exporter = exporter
        self.project_service = project_service
        self.adapter = NumbatAdapter()
        self._lock = threading.Lock()
        self._runs: dict[str, RunRecord] = {}
        self._load_existing_runs()

    def _load_existing_runs(self) -> None:
        for path in PROJECTS_DIR.glob("*/runs/*/run.json"):
            payload = self.store.read_json(path, default=None)
            if payload:
                record = RunRecord(**payload)
                self._runs[record.id] = record

    def _write_run(self, run: RunRecord) -> RunRecord:
        path = Path(run.output_dir) / "run.json"
        self.store.write_json(path, run.model_dump())
        self._runs[run.id] = run
        return run

    def list_runs(self) -> list[RunRecord]:
        return sorted(self._runs.values(), key=lambda item: item.created_at, reverse=True)

    def get_run(self, run_id: str) -> RunRecord:
        if run_id not in self._runs:
            raise FileNotFoundError(f"Run '{run_id}' was not found.")
        return self._runs[run_id]

    def create_run(self, payload: RunRequest, *, defer_execution: bool = False, lab_id: str | None = None) -> RunRecord:
        now = datetime.now(UTC).isoformat()
        run_id = make_id("run")
        project_dir = PROJECTS_DIR / (payload.project_id or "scratch") / "runs" / run_id
        log_path = project_dir / RUN_LOG_NAME
        result_path = project_dir / RUN_RESULT_NAME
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
            log_path=str(log_path),
            result_path=None if payload.preview_only else str(result_path),
            geometry=payload.geometry,
            simulation=payload.simulation,
            summary={},
            lab_id=lab_id,
        )
        self._write_run(record)
        if payload.project_id:
            self.project_service.add_run(payload.project_id, run_id)
        if not payload.preview_only and not defer_execution:
            thread = threading.Thread(target=self._execute_run, args=(run_id,), daemon=True)
            thread.start()
        return record

    def mark_running(self, run_id: str) -> RunRecord:
        with self._lock:
            run = self.get_run(run_id)
            run.status = "running"
            run.updated_at = datetime.now(UTC).isoformat()
            self._write_run(run)
            self._log(run, f"[{run.updated_at}] Lab worker started (process-isolated NumBAT solve)")
            return run

    def complete_deferred_run(self, run_id: str, result: dict | None = None, error: str | None = None) -> RunRecord:
        with self._lock:
            run = self.get_run(run_id)
            if error:
                run.status = "failed"
                run.error = error
                self._log(run, f"Lab run failed: {error}")
            else:
                self.store.write_json(Path(run.result_path or ""), result or {})
                run.status = "done"
                run.summary = (result or {}).get("summary", {})
                self._log(run, "Lab run completed successfully")
            run.updated_at = datetime.now(UTC).isoformat()
            return self._write_run(run)

    def _log(self, run: RunRecord, message: str) -> None:
        self.store.append_line(Path(run.log_path), message)

    def _execute_run(self, run_id: str) -> None:
        with self._lock:
            run = self.get_run(run_id)
            run.status = "running"
            run.updated_at = datetime.now(UTC).isoformat()
            self._write_run(run)
            self._log(run, f"[{run.updated_at}] Preparing circular fiber workflow")
            self._log(run, f"NumBAT status: {self.adapter.status}")
            try:
                for step in ("materials", "geometry", "em solve", "acoustic solve", "gain extraction"):
                    self._log(run, f"Step: {step}")
                    time.sleep(0.15)
                with Path(run.log_path).open("a", encoding="utf-8") as log_stream, redirect_stdout(log_stream), redirect_stderr(log_stream):
                    result = run_numbat_workflow(self.adapter, run.geometry, run.simulation, Path(run.output_dir))
                    result["run_id"] = run.id
                    self.store.write_json(Path(run.result_path or ""), result)
                    run.status = "done"
                    run.summary = result.get("summary", {})
                    run.result_path = run.result_path
                self._log(run, "Run completed successfully")
            except Exception as exc:
                run.status = "failed"
                run.error = str(exc)
                self._log(run, f"Run failed: {exc}")
            run.updated_at = datetime.now(UTC).isoformat()
            self._write_run(run)

    def rerun(self, run_id: str) -> RunRecord:
        previous = self.get_run(run_id)
        return self.create_run(RunRequest(project_id=previous.project_id, geometry=previous.geometry, simulation=previous.simulation))
