from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.geometry import FiberGeometry
from app.schemas.project import ProjectRecord
from app.schemas.simulation import SimulationConfig


class RunRequest(BaseModel):
    project_id: str | None = None
    project: ProjectRecord | None = None
    geometry: FiberGeometry
    simulation: SimulationConfig
    preview_only: bool = False


class RunRecord(BaseModel):
    id: str
    project_id: str | None = None
    status: str
    created_at: str
    updated_at: str
    project_name: str
    output_dir: str
    script_path: str
    log_path: str
    result_path: str | None = None
    geometry: FiberGeometry
    simulation: SimulationConfig
    summary: dict = Field(default_factory=dict)
    error: str | None = None
    lab_id: str | None = None


class RunLogResponse(BaseModel):
    run_id: str
    content: str


class ResultComparisonRequest(BaseModel):
    run_ids: list[str]
