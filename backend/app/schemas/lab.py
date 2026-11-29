from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from app.schemas.geometry import FiberGeometry
from app.schemas.simulation import SimulationConfig, SweepDefinition


class LabCreateRequest(BaseModel):
    project_id: str | None = None
    name: str = "SBS parameter sweep"
    geometry: FiberGeometry
    simulation: SimulationConfig
    sweeps: list[SweepDefinition] = Field(default_factory=list)
    max_workers: int = 1

    @field_validator("max_workers")
    @classmethod
    def sensible_worker_count(cls, value: int) -> int:
        if value < 1:
            raise ValueError("At least one worker is required.")
        return min(value, 64)


class LabRecord(BaseModel):
    id: str
    project_id: str | None = None
    name: str
    status: str
    created_at: str
    updated_at: str
    max_workers: int
    total_runs: int
    completed_runs: int = 0
    failed_runs: int = 0
    run_ids: list[str] = Field(default_factory=list)
    sweeps: list[SweepDefinition] = Field(default_factory=list)
    summary: dict = Field(default_factory=dict)
    error: str | None = None
