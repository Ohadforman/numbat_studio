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
    kind: str = "sweep"  # "sweep" | "convergence"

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
    cancelled_runs: int = 0
    kind: str = "sweep"
    run_ids: list[str] = Field(default_factory=list)
    sweeps: list[SweepDefinition] = Field(default_factory=list)
    summary: dict = Field(default_factory=dict)
    error: str | None = None


class ConvergenceRequest(BaseModel):
    """Re-run one design at increasing mesh resolution."""

    project_id: str | None = None
    name: str = "Mesh convergence check"
    geometry: FiberGeometry
    simulation: SimulationConfig
    factors: list[float] = Field(default_factory=lambda: [1.0, 1.5, 2.0])
    max_workers: int = 1
    frequency_tolerance: float = 0.005  # relative change allowed between the two finest meshes
    gain_tolerance: float = 0.05

    @field_validator("factors")
    @classmethod
    def at_least_two(cls, value: list[float]) -> list[float]:
        cleaned = sorted({float(v) for v in value if float(v) > 0})
        if len(cleaned) < 2:
            raise ValueError("A convergence check needs at least two distinct mesh factors.")
        return cleaned
