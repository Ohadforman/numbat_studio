from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException

from app.schemas.run import RunRequest, RunLogResponse
from app.services.run_service import RunService


def build_router(runs: RunService) -> APIRouter:
    router = APIRouter(prefix="/api/runs", tags=["runs"])

    @router.get("")
    def list_runs():
        return runs.list_runs()

    @router.post("")
    def create_run(payload: RunRequest):
        return runs.create_run(payload)

    @router.get("/{run_id}")
    def get_run(run_id: str):
        return runs.get_run(run_id)

    @router.get("/{run_id}/logs", response_model=RunLogResponse)
    def get_logs(run_id: str):
        run = runs.get_run(run_id)
        return RunLogResponse(run_id=run_id, content=Path(run.log_path).read_text(encoding="utf-8") if Path(run.log_path).exists() else "")

    @router.post("/{run_id}/cancel")
    def cancel(run_id: str):
        try:
            return runs.cancel(run_id)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post("/{run_id}/rerun")
    def rerun(run_id: str):
        return runs.rerun(run_id)

    return router

