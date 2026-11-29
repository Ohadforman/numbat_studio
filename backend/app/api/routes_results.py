from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.schemas.run import ResultComparisonRequest
from app.services.results_service import ResultsService
from app.services.run_service import RunService


def build_router(results: ResultsService, runs: RunService) -> APIRouter:
    router = APIRouter(prefix="/api/results", tags=["results"])

    @router.get("/{run_id}")
    def get_result(run_id: str):
        run = runs.get_run(run_id)
        if not run.result_path:
            return {"run_id": run_id, "status": run.status}
        return results.load_result(Path(run.result_path), run_id=run_id, output_dir=Path(run.output_dir))

    @router.get("/{run_id}/artifacts/{artifact_path:path}")
    def get_result_artifact(run_id: str, artifact_path: str):
        run = runs.get_run(run_id)
        output_dir = Path(run.output_dir).resolve()
        candidate = (output_dir / artifact_path).resolve()
        try:
            candidate.relative_to(output_dir)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail="Artifact was not found.") from exc
        if not candidate.exists() or not candidate.is_file():
            raise HTTPException(status_code=404, detail="Artifact was not found.")
        return FileResponse(candidate)

    @router.post("/compare")
    def compare_results(payload: ResultComparisonRequest):
        result_payloads = []
        for run_id in payload.run_ids:
            run = runs.get_run(run_id)
            if run.result_path:
                result = results.load_result(Path(run.result_path), run_id=run_id, output_dir=Path(run.output_dir))
                result_payloads.append(result)
        return results.compare(result_payloads)

    return router
