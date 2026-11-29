from __future__ import annotations

from fastapi import APIRouter

from app.schemas.run import RunRequest
from app.services.export_service import ExportService


def build_router(exporter: ExportService) -> APIRouter:
    router = APIRouter(prefix="/api/exports", tags=["exports"])

    @router.post("/script")
    def export_script(payload: RunRequest):
        return {"script": exporter.render_script(payload.geometry, payload.simulation)}

    return router

