from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.schemas.geometry import FiberGeometry
from app.schemas.simulation import MeshControls, SimulationConfig, SmartDefaultsRequest
from app.services.geometry_service import GeometryService

DEFAULT_OUTPUTS = {
    "em_mode_heatmaps_e": True,
    "em_mode_heatmaps_h": False,
    "ac_mode_heatmaps": True,
    "ac_mode_cuts_1d": False,
    "gain_spectrum_linear": True,
    "gain_spectrum_log": True,
    "gain_spectrum_db": True,
    "gain_spectrum_zoom": True,
    "export_spectrum_csv": True,
    "write_em_field_data": False,
    "write_ac_field_data": False,
}


class ProfileImportRequest(BaseModel):
    text: str
    name: str = "Measured profile"
    fiber_diameter_um: float = 125.0
    rings: int = 12
    cladding_index: float = 1.444
    velocity_scale: float = 1.0
    preform_radius: float | None = None
    write_materials: bool = True


def build_router(geometry_service: GeometryService) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["geometry", "simulation"])

    @router.post("/geometry/import-profile")
    def import_profile(payload: ProfileImportRequest):
        from app.services.profile_service import build_from_profile

        try:
            return build_from_profile(**payload.model_dump())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/geometry/presets")
    def geometry_presets():
        return geometry_service.presets()

    @router.post("/geometry/validate")
    def validate_geometry(payload: FiberGeometry):
        return geometry_service.validate(payload)

    @router.post("/simulation/smart-defaults")
    def smart_defaults(payload: SmartDefaultsRequest):
        wizard_profiles = {
            "sbs_gain": {"em_modes": 8, "acoustic_modes": 10, "radial_resolution": 160},
            "dispersion_scan": {"em_modes": 12, "acoustic_modes": 4, "radial_resolution": 120},
            "mode_screening": {"em_modes": 16, "acoustic_modes": 6, "radial_resolution": 100},
        }
        profile = wizard_profiles.get(payload.study_type, wizard_profiles["sbs_gain"])
        return SimulationConfig(
            project_name=f"{payload.study_type.replace('_', ' ').title()} Study",
            wavelength_nm=payload.wavelength_nm,
            em_modes=profile["em_modes"],
            acoustic_modes=profile["acoustic_modes"],
            domain_radius_um=80.0 if payload.emphasis == "robust" else 62.5,
            mesh=MeshControls(
                radial_resolution=profile["radial_resolution"],
                boundary_padding_um=10.0 if payload.emphasis == "robust" else 6.0,
                polynomial_order=2,
            ),
            advanced={
                "cache_modes": True,
                "radiation_loss_estimate": payload.emphasis != "fast",
                "study_type": payload.study_type,
                "outputs": DEFAULT_OUTPUTS,
            },
        )

    return router
