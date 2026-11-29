from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import routes_exports, routes_geometry, routes_health, routes_labs, routes_materials, routes_projects, routes_results, routes_runs
from app.config import ensure_workspace
from app.persistence.file_store import FileStore
from app.services.export_service import ExportService
from app.services.geometry_service import GeometryService
from app.services.material_service import MaterialService
from app.services.lab_service import LabService
from app.services.project_service import ProjectService
from app.services.results_service import ResultsService
from app.services.run_service import RunService


def create_app() -> FastAPI:
    ensure_workspace()
    store = FileStore()
    exporter = ExportService()
    projects = ProjectService(store)
    runs = RunService(store, exporter, projects)
    labs = LabService(store, runs)
    materials = MaterialService(store)
    geometry = GeometryService()
    results = ResultsService(store)

    app = FastAPI(title="NumBAT Studio API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(routes_health.build_router(runs))
    app.include_router(routes_materials.build_router(materials))
    app.include_router(routes_geometry.build_router(geometry))
    app.include_router(routes_projects.build_router(projects))
    app.include_router(routes_runs.build_router(runs))
    app.include_router(routes_labs.build_router(labs))
    app.include_router(routes_results.build_router(results, runs))
    app.include_router(routes_exports.build_router(exporter))

    @app.get("/")
    def root() -> dict[str, str]:
        return {"message": "NumBAT Studio backend is running"}

    return app


app = create_app()
