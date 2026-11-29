from __future__ import annotations

from fastapi import APIRouter

from app.schemas.materials import MaterialCreateRequest
from app.services.material_service import MaterialService


def build_router(materials: MaterialService) -> APIRouter:
    router = APIRouter(prefix="/api/materials", tags=["materials"])

    @router.get("")
    def list_materials():
        return materials.list_materials()

    @router.get("/compare/{material_ids}")
    def compare_materials(material_ids: str):
        ids = [item for item in material_ids.split(",") if item]
        return materials.compare_materials(ids)

    @router.get("/{material_id}")
    def get_material(material_id: str):
        return materials.get_material(material_id)

    @router.post("")
    def create_material(payload: MaterialCreateRequest):
        return materials.save_material(payload)

    @router.put("/{material_id}")
    def update_material(material_id: str, payload: MaterialCreateRequest):
        return materials.save_material(payload, material_id=material_id)

    @router.post("/{material_id}/duplicate")
    def duplicate_material(material_id: str):
        return materials.duplicate_material(material_id)

    return router
