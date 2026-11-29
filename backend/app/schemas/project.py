from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.geometry import FiberGeometry
from app.schemas.materials import MaterialRecord
from app.schemas.simulation import SimulationConfig


class ProjectSummary(BaseModel):
    id: str
    name: str
    tags: list[str] = Field(default_factory=list)
    notes: str | None = None
    updated_at: str


class ProjectRecord(BaseModel):
    id: str
    name: str
    tags: list[str] = Field(default_factory=list)
    notes: str | None = None
    created_at: str
    updated_at: str
    geometry: FiberGeometry
    simulation: SimulationConfig
    pinned_material_ids: list[str] = Field(default_factory=list)
    custom_materials: list[MaterialRecord] = Field(default_factory=list)
    run_history: list[str] = Field(default_factory=list)


class ProjectCreateRequest(BaseModel):
    name: str
    tags: list[str] = Field(default_factory=list)
    notes: str | None = None
    geometry: FiberGeometry
    simulation: SimulationConfig
    pinned_material_ids: list[str] = Field(default_factory=list)
    custom_materials: list[MaterialRecord] = Field(default_factory=list)

