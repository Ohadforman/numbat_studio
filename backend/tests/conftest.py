from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


STANDARD_FIBER = {
    "name": "Standard Fiber",
    "type": "concentric_circular_fiber",
    "layers": [
        {"id": "core", "name": "Core", "material_id": "germania_doped_silica", "radius_um": 4.1, "color": "#28b4ff", "visible": True},
        {"id": "cladding", "name": "Cladding", "material_id": "silica_fused", "radius_um": 62.5, "color": "#6058ff", "visible": True},
    ],
    "show_jacket_overlay": False,
}


@pytest.fixture(autouse=True)
def synthetic_by_default(monkeypatch):
    """Tests use the fast synthetic engine unless NUMBAT_REAL_TESTS=1.

    The environment variable is inherited by spawned solver processes too.
    Real-NumBAT validation lives in tools/real_runs.py.
    """
    if os.environ.get("NUMBAT_REAL_TESTS") != "1":
        monkeypatch.setenv("NUMBAT_STUDIO_FORCE_SYNTHETIC", "1")


@pytest.fixture
def geometry():
    from app.schemas.geometry import FiberGeometry

    return FiberGeometry(**STANDARD_FIBER)


@pytest.fixture
def simulation():
    from app.schemas.simulation import SimulationConfig

    return SimulationConfig(project_name="pytest")


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    """Point every service at a throw-away projects folder."""
    import app.services.lab_service as lab_service
    import app.services.run_service as run_service

    projects = tmp_path / "projects"
    projects.mkdir()
    monkeypatch.setattr(run_service, "PROJECTS_DIR", projects)
    monkeypatch.setattr(lab_service, "PROJECTS_DIR", projects)
    return projects


@pytest.fixture
def services(workspace):
    from app.persistence.file_store import FileStore
    from app.services.export_service import ExportService
    from app.services.project_service import ProjectService

    store = FileStore()
    return store, ExportService(), ProjectService(store)
