"""Find out exactly why NumBAT's compiled module (nb_fortran) does not load on this station.

Run with station\\diagnose_numbat.bat. Prints a NUMBAT DIAGNOSIS block to paste in the chat.
"""
from __future__ import annotations

import ctypes
import glob
import os
import struct
import sys
import traceback

lines: list[str] = []


def say(msg: str = "") -> None:
    print(msg)
    lines.append(msg)


def pe_imports(path: str) -> list[str]:
    """DLL names a Windows .pyd/.dll imports (minimal PE import-table reader)."""
    with open(path, "rb") as fh:
        data = fh.read()
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    n_sections = struct.unpack_from("<H", data, pe + 6)[0]
    opt_size = struct.unpack_from("<H", data, pe + 20)[0]
    opt = pe + 24
    magic = struct.unpack_from("<H", data, opt)[0]
    dd = opt + (112 if magic == 0x20B else 96)
    imp_rva = struct.unpack_from("<I", data, dd + 8)[0]
    sections = []
    sec = opt + opt_size
    for i in range(n_sections):
        va, raw_size, raw_ptr = struct.unpack_from("<III", data, sec + i * 40 + 12)
        vsize = struct.unpack_from("<I", data, sec + i * 40 + 8)[0]
        sections.append((va, max(vsize, raw_size), raw_ptr))

    def off(rva: int) -> int:
        for va, size, ptr in sections:
            if va <= rva < va + size:
                return rva - va + ptr
        raise ValueError(rva)

    names, p = [], off(imp_rva)
    while True:
        name_rva = struct.unpack_from("<I", data, p + 12)[0]
        if name_rva == 0:
            break
        q = off(name_rva)
        names.append(data[q:data.index(b"\0", q)].decode("ascii", "replace"))
        p += 20
    return names


def main() -> None:
    say("===== NUMBAT DIAGNOSIS (copy from here) =====")
    say(f"python {sys.version.split()[0]} | {sys.executable}")
    backend = os.environ.get("NUMBAT_BACKEND_DIR", "")
    say(f"NUMBAT_BACKEND_DIR={backend} exists={os.path.isdir(backend)}")
    dll_dirs = [d for d in os.environ.get("NUMBAT_DLL_DIRS", "").split(";") if d]
    say(f"NUMBAT_DLL_DIRS: {len(dll_dirs)} folders")
    for d in dll_dirs:
        say(f"  {d}  ({len(glob.glob(os.path.join(d, '*.dll')))} dll)")
    try:
        import numpy
        say(f"numpy {numpy.__version__}")
    except Exception as exc:  # noqa: BLE001
        say(f"numpy NOT importable: {exc}")

    fdir = os.path.join(backend, "fortran")
    pyds = glob.glob(os.path.join(fdir, "nb_fortran*"))
    say(f"fortran dir: {fdir} exists={os.path.isdir(fdir)} __init__={os.path.exists(os.path.join(fdir, '__init__.py'))}")
    say(f"nb_fortran files: {[os.path.basename(p) for p in pyds]}")

    handles = []
    for d in dll_dirs + [backend, fdir]:
        if os.path.isdir(d) and hasattr(os, "add_dll_directory"):
            handles.append(os.add_dll_directory(d))

    for pyd in [p for p in pyds if p.lower().endswith(".pyd")]:
        try:
            deps = pe_imports(pyd)
        except Exception as exc:  # noqa: BLE001
            say(f"could not read imports of {pyd}: {exc}")
            continue
        say(f"{os.path.basename(pyd)} needs: {', '.join(deps)}")
        for dep in deps:
            if dep.lower().startswith(("api-ms-", "ext-ms-")):
                continue
            try:
                ctypes.WinDLL(dep)
                status = "ok"
            except OSError as exc:
                status = f"MISSING ({exc})"
                hits = [h for d in dll_dirs for h in glob.glob(os.path.join(d, dep))]
                if hits:
                    status += f" - but present at {hits[0]} (dependency of it missing?)"
            say(f"   {dep}: {status}")

    sys.path.insert(0, backend)
    try:  # same IPython stand-in the studio uses (NumBAT 2.1.7 imports IPython.display)
        sys.path.insert(0, os.path.join(os.environ.get("SBS_REPO", "."), "backend"))
        from app.numbat_adapter.adapter import ensure_ipython_display
        ensure_ipython_display()
        say(f"IPython: {'stand-in' if getattr(sys.modules.get('IPython'), '__numbat_studio_stub__', False) else 'installed'}")
    except Exception as exc:  # noqa: BLE001
        say(f"IPython stand-in not applied: {exc}")
    for label, stmt in (("from fortran import nb_fortran", "from fortran import nb_fortran"),
                        ("import numbat", "import numbat")):
        try:
            exec(stmt, {})
            say(f"{label}: OK")
        except BaseException as exc:  # noqa: BLE001  (numbat calls sys.exit on failure)
            tb = traceback.format_exception(type(exc), exc, exc.__traceback__)
            say(f"{label}: FAILED {type(exc).__name__}: {exc}")
            for t in tb[-4:]:
                for ln in t.rstrip().splitlines():
                    say("   " + ln)
            if label.startswith("from fortran"):
                continue
    say("===== END NUMBAT DIAGNOSIS =====")
    out = os.path.join(os.environ.get("SBS_REPO", "."), "station", "reports", "numbat_diagnosis.txt")
    try:
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        print(f"\nSaved: {out}")
    except OSError:
        pass


if __name__ == "__main__":
    main()
