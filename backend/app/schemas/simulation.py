from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SweepDefinition(BaseModel):
    parameter: str
    values: list[Any] = Field(default_factory=list)
    label: str | None = None


class MeshControls(BaseModel):
    radial_resolution: int = 120
    boundary_padding_um: float = 8.0
    polynomial_order: int = 2


class SimulationConfig(BaseModel):
    project_name: str
    wavelength_nm: float = 1550.0
    em_modes: int = 8
    acoustic_modes: int = 6
    pump_mode: int = 0
    stokes_mode: int = 0
    domain_radius_um: float = 62.5
    mesh: MeshControls = Field(default_factory=MeshControls)
    solver_backend: str = "petsc"
    output_folder_name: str = "latest"
    notes: str | None = None
    advanced: dict[str, Any] = Field(default_factory=dict)
    sweeps: list[SweepDefinition] = Field(default_factory=list)


class SmartDefaultsRequest(BaseModel):
    study_type: str
    emphasis: str = "balanced"
    wavelength_nm: float = 1550.0

