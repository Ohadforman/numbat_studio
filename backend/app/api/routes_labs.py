from __future__ import annotations

from fastapi import APIRouter

from app.schemas.lab import LabCreateRequest
from app.services.lab_service import LabService


def build_router(labs: LabService) -> APIRouter:
    router = APIRouter(prefix="/api/labs", tags=["labs"])

    @router.get("")
    def list_labs():
        return labs.list_labs()

    @router.post("")
    def create_lab(payload: LabCreateRequest):
        return labs.create_lab(payload)

    @router.get("/{lab_id}")
    def get_lab(lab_id: str):
        return labs.get_lab(lab_id)

    return router
