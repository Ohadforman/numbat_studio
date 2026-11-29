from __future__ import annotations

from fastapi import APIRouter

from app.services.run_service import RunService


def build_router(run_service: RunService) -> APIRouter:
    router = APIRouter(prefix="/api/environment", tags=["environment"])

    @router.get("/status")
    def environment_status() -> dict:
        return {
            "api": "ok",
            "numbat": run_service.adapter.status,
            "workspace_ready": True,
        }

    return router

