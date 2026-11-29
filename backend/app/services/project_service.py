from __future__ import annotations

from datetime import datetime, UTC
from pathlib import Path

from app.config import PRESETS_DIR, PROJECTS_DIR
from app.persistence.file_store import FileStore
from app.schemas.project import ProjectCreateRequest, ProjectRecord, ProjectSummary
from app.utils.ids import make_id, slugify


class ProjectService:
    def __init__(self, store: FileStore) -> None:
        self.store = store

    def _project_file(self, project_id: str) -> Path:
        return PROJECTS_DIR / project_id / "project.json"

    def list_projects(self) -> list[ProjectSummary]:
        items = []
        for path in sorted(PROJECTS_DIR.glob("*/project.json")):
            payload = self.store.read_json(path, default=None)
            if payload:
                record = ProjectRecord(**payload)
                items.append(
                    ProjectSummary(
                        id=record.id,
                        name=record.name,
                        tags=record.tags,
                        notes=record.notes,
                        updated_at=record.updated_at,
                    )
                )
        return sorted(items, key=lambda item: item.updated_at, reverse=True)

    def get_project(self, project_id: str) -> ProjectRecord:
        payload = self.store.read_json(self._project_file(project_id), default=None)
        if not payload:
            raise FileNotFoundError(f"Project '{project_id}' was not found.")
        return ProjectRecord(**payload)

    def save_project(self, payload: ProjectCreateRequest, project_id: str | None = None) -> ProjectRecord:
        now = datetime.now(UTC).isoformat()
        existing = self.get_project(project_id) if project_id and self._project_file(project_id).exists() else None
        record = ProjectRecord(
            id=project_id or make_id("prj"),
            name=payload.name,
            tags=payload.tags,
            notes=payload.notes,
            created_at=existing.created_at if existing else now,
            updated_at=now,
            geometry=payload.geometry,
            simulation=payload.simulation,
            pinned_material_ids=payload.pinned_material_ids,
            custom_materials=payload.custom_materials,
            run_history=existing.run_history if existing else [],
        )
        self.store.write_json(self._project_file(record.id), record.model_dump())
        export_path = PRESETS_DIR / f"{slugify(record.name)}.json"
        self.store.write_json(export_path, record.model_dump())
        return record

    def duplicate_project(self, project_id: str) -> ProjectRecord:
        existing = self.get_project(project_id)
        request = ProjectCreateRequest(
            name=f"{existing.name} Copy",
            tags=existing.tags,
            notes=existing.notes,
            geometry=existing.geometry,
            simulation=existing.simulation,
            pinned_material_ids=existing.pinned_material_ids,
            custom_materials=existing.custom_materials,
        )
        return self.save_project(request)

    def export_project(self, project_id: str) -> dict:
        return self.get_project(project_id).model_dump()

    def import_project(self, payload: ProjectCreateRequest) -> ProjectRecord:
        return self.save_project(payload)

    def add_run(self, project_id: str, run_id: str) -> None:
        record = self.get_project(project_id)
        if run_id not in record.run_history:
            record.run_history.insert(0, run_id)
        self.store.write_json(self._project_file(project_id), record.model_dump())

