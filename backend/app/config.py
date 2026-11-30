from __future__ import annotations

from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
APP_DIR = BACKEND_DIR / "app"
PROJECTS_DIR = ROOT_DIR / "projects"
CUSTOM_MATERIALS_DIR = ROOT_DIR / "custom_materials"
EXPORTS_DIR = ROOT_DIR / "exports"
PRESETS_DIR = ROOT_DIR / "presets"
DATA_DIR = APP_DIR / "data"
SEED_MATERIALS_FILE = DATA_DIR / "seed_materials.json"
RUN_LOG_NAME = "run.log"
RUN_RESULT_NAME = "result.json"
RUN_SCRIPT_NAME = "generated_numbat_run.py"
VENDOR_DIR = ROOT_DIR / "vendor"
VENDOR_NUMBAT_DIR = VENDOR_DIR / "NumBAT"
# NUMBAT_BACKEND_DIR lets a machine use a separately installed NumBAT (e.g. the
# official Windows binary install on the offline station) instead of vendor/.
import os as _os

VENDOR_NUMBAT_BACKEND_DIR = Path(_os.environ["NUMBAT_BACKEND_DIR"]) if _os.environ.get("NUMBAT_BACKEND_DIR") else VENDOR_NUMBAT_DIR / "backend"
MPL_CONFIG_DIR = ROOT_DIR / ".mplconfig"
CACHE_DIR = ROOT_DIR / ".cache"


def ensure_workspace() -> None:
    for folder in (
        PROJECTS_DIR,
        CUSTOM_MATERIALS_DIR,
        EXPORTS_DIR,
        PRESETS_DIR,
        DATA_DIR,
        MPL_CONFIG_DIR,
        CACHE_DIR,
    ):
        folder.mkdir(parents=True, exist_ok=True)
