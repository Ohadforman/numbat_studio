from __future__ import annotations

from fastapi import APIRouter

from app.schemas.project import ProjectCreateRequest
from app.services.project_service import ProjectService


def build_router(projects: ProjectService) -> APIRouter:
    router = APIRouter(prefix="/api/projects", tags=["projects"])

    @router.get("")
    def list_projects():
        return projects.list_projects()

    @router.post("")
    def create_project(payload: ProjectCreateRequest):
        return projects.save_project(payload)

    @router.get("/{project_id}")
    def get_project(project_id: str):
        return projects.get_project(project_id)

    @router.put("/{project_id}")
    def update_project(project_id: str, payload: ProjectCreateRequest):
        return projects.save_project(payload, project_id=project_id)

    @router.post("/{project_id}/duplicate")
    def duplicate_project(project_id: str):
        return projects.duplicate_project(project_id)

    @router.get("/{project_id}/export")
    def export_project(project_id: str):
        return projects.export_project(project_id)

    @router.post("/import")
    def import_project(payload: ProjectCreateRequest):
        return projects.import_project(payload)

    return router

