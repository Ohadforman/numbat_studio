from __future__ import annotations

import importlib
import os
import shutil
import sys
from pathlib import Path
from typing import Any

from app.config import CACHE_DIR, DATA_DIR, MPL_CONFIG_DIR, VENDOR_NUMBAT_BACKEND_DIR

STUDIO_MATERIALS_DIR = DATA_DIR / "numbat_materials"


def install_studio_materials(target_dir: Path | None = None) -> list[str]:
    """Copy Studio-supplied material JSON files into NumBAT's material_data folder.

    NumBAT only reads materials from its own folder, so this keeps the Studio's
    materials available even after the vendored NumBAT is replaced/updated.
    """
    target = target_dir or (VENDOR_NUMBAT_BACKEND_DIR / "material_data")
    if not target.is_dir():
        return []
    installed = []
    for source in sorted(STUDIO_MATERIALS_DIR.rglob("*.json")):
        destination = target / source.name
        if not destination.exists() or destination.read_bytes() != source.read_bytes():
            shutil.copyfile(source, destination)
            installed.append(source.name)
    return installed



def ensure_ipython_display() -> None:
    """NumBAT >= 2.1.7 imports IPython.display only to show HTML in notebooks.

    The offline station has no IPython; give NumBAT a tiny no-op stand-in so the
    solver loads (the notebook display functions are never used here).
    """
    import importlib.util
    import types

    if "IPython" in sys.modules or importlib.util.find_spec("IPython") is not None:
        return
    ipy = types.ModuleType("IPython")
    disp = types.ModuleType("IPython.display")

    class _Shown:  # HTML, Markdown, ... just keep their data
        def __init__(self, data=None, *args, **kwargs):
            self.data = data

    def display(*objs, **kwargs):  # noqa: ARG001 - notebooks only
        return None

    for name in ("HTML", "Markdown", "Math", "Latex", "Image", "Video", "SVG", "JSON"):
        setattr(disp, name, _Shown)
    disp.display = display
    ipy.display = disp
    ipy.__numbat_studio_stub__ = True
    sys.modules["IPython"] = ipy
    sys.modules["IPython.display"] = disp

class NumbatAdapter:
    """
    Keeps NumBAT-specific imports behind a single interface.
    If different NumBAT installations expose different module paths or helper
    names, adapt only this file and workflow.py rather than the API layer.
    """

    def __init__(self) -> None:
        self._module = None
        self._error: str | None = None
        self._prepare_environment()
        self._module = self._try_import()

    def _prepare_environment(self) -> None:
        os.environ.setdefault("MPLCONFIGDIR", str(MPL_CONFIG_DIR))
        os.environ.setdefault("XDG_CACHE_HOME", str(CACHE_DIR))
        os.environ.setdefault("MPLBACKEND", "Agg")
        try:
            import matplotlib

            matplotlib.use("Agg", force=True)
        except BaseException:
            pass
        try:
            install_studio_materials()
        except OSError as exc:  # pragma: no cover - read-only installs
            print(f"Could not install NumBAT Studio materials: {exc}")
        self._register_windows_dll_dirs()
        # NumBAT >= 2.1.7 does `import git`; without a git.exe GitPython must stay quiet
        os.environ.setdefault("GIT_PYTHON_REFRESH", "quiet")
        backend_path = str(VENDOR_NUMBAT_BACKEND_DIR)
        if backend_path not in sys.path:
            sys.path.insert(0, backend_path)

    @staticmethod
    def _register_windows_dll_dirs() -> None:
        """Python >= 3.8 on Windows ignores PATH for DLLs of extension modules.

        Register NUMBAT_DLL_DIRS (os.pathsep-separated) plus any folder inside
        the NumBAT install that contains DLLs (math libraries next to
        nb_fortran.pyd).
        """
        if os.name != "nt" or not hasattr(os, "add_dll_directory"):
            return
        candidates = [Path(p) for p in os.environ.get("NUMBAT_DLL_DIRS", "").split(os.pathsep) if p]
        root = VENDOR_NUMBAT_BACKEND_DIR.parent
        for sub in ("backend", "backend/fortran", "usr_local/bin", "usr_local/lib", "bin", "lib"):
            candidates.append(root / sub)
        for folder in candidates:
            try:
                if folder.is_dir() and any(folder.glob("*.dll")):
                    os.add_dll_directory(str(folder))
            except OSError:
                pass

    def _try_import(self) -> Any | None:
        if os.environ.get("NUMBAT_STUDIO_FORCE_SYNTHETIC") == "1":
            # Used by the test-suite to keep tests fast and deterministic.
            self._error = "NumBAT disabled by NUMBAT_STUDIO_FORCE_SYNTHETIC=1"
            return None
        ensure_ipython_display()
        fortran_error = None
        try:  # NumBAT hides the real reason (missing DLL, numpy ABI, ...) behind a generic message
            importlib.import_module("fortran.nb_fortran")
        except BaseException as exc:  # pragma: no cover - platform specific
            fortran_error = f"nb_fortran: {type(exc).__name__}: {exc}"
        for candidate in ("numbat", "NumBAT", "backend.numbat"):
            try:
                return importlib.import_module(candidate)
            except BaseException as exc:  # pragma: no cover - defensive integration code
                self._error = str(exc)
        if fortran_error:
            self._error = fortran_error + " (run station\\diagnose_numbat.bat)"
        return None

    @property
    def available(self) -> bool:
        return self._module is not None

    @property
    def version(self) -> str | None:
        try:
            import nbversion  # type: ignore

            return getattr(nbversion, "NUMBAT_VERSION_STR_MMM", None)
        except Exception:  # noqa: BLE001
            return None

    @property
    def status(self) -> dict[str, Any]:
        return {
            "installed": self.available,
            "module": getattr(self._module, "__name__", None),
            "version": self.version,
            "backend_dir": str(VENDOR_NUMBAT_BACKEND_DIR),
            "detail": "NumBAT detected from vendored local source" if self.available else (self._error or "NumBAT import not found"),
        }

    def module(self) -> Any:
        if not self._module:
            raise RuntimeError("NumBAT is not installed in the active Python environment.")
        return self._module
