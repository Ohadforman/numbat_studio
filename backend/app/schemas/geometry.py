from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class FiberLayer(BaseModel):
    id: str
    name: str
    material_id: str
    radius_um: float = Field(gt=0)
    color: str = "#60a5fa"
    visible: bool = True


class FiberGeometry(BaseModel):
    name: str
    type: str = "concentric_circular_fiber"
    layers: list[FiberLayer] = Field(min_length=1)
    show_jacket_overlay: bool = False

    @field_validator("layers")
    @classmethod
    def validate_radii(cls, layers: list[FiberLayer]) -> list[FiberLayer]:
        radii = [layer.radius_um for layer in layers]
        if radii != sorted(radii):
            raise ValueError("Layer radii must increase monotonically from core outward.")
        return layers


class GeometryValidationResponse(BaseModel):
    is_valid: bool
    warnings: list[str]
    summary_rows: list[dict[str, str | float]]
    outer_radius_um: float
    annotations: list[dict[str, str | float]]


class GeometryPreset(BaseModel):
    id: str
    label: str
    description: str
    geometry: FiberGeometry

