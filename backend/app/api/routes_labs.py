from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.schemas.lab import ConvergenceRequest, LabCreateRequest
from app.services.lab_service import LabService


def build_router(labs: LabService) -> APIRouter:
    router = APIRouter(prefix="/api/labs", tags=["labs"])

    @router.get("")
    def list_labs():
        return labs.list_labs()

    @router.post("")
    def create_lab(payload: LabCreateRequest):
        try:
            return labs.create_lab(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/convergence")
    def create_convergence(payload: ConvergenceRequest):
        try:
            return labs.create_convergence(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/{lab_id}")
    def get_lab(lab_id: str):
        try:
            return labs.get_lab(lab_id)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.post("/{lab_id}/cancel")
    def cancel_lab(lab_id: str):
        try:
            return labs.cancel_lab(lab_id)
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    return router
