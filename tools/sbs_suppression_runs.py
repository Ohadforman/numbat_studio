"""10/130 fibre: standard GeO2 core vs Al2O3/GeO2 co-doped (acoustically
anti-guiding) core -- the SBS-suppression method of Li et al., Opt. Express
15, 8290 (2007) (6 dB higher SBS threshold measured) and Corning patent
US7558461.

Every design has the SAME optical index step (NA 0.08 -> dn = 0.00222), so
the optical mode is identical; only the fraction f of the index step that
comes from Al2O3 instead of GeO2 changes:
    f = 0      standard Ge-doped core (acoustically guiding)
    f = 0.5    ~acoustically matched core
    f = 1      Al-only core (anti-guiding, V_L about 1 % faster than the cladding)

A. Lab sweep of f = 0, 0.25, 0.5, 0.75, 1 at a 25 um solve radius
B. Truncation sensitivity (20 / 25 / 35 um) for f = 0 and f = 1
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.config import ensure_workspace  # noqa: E402
from app.numbat_adapter.adapter import install_studio_materials  # noqa: E402
from app.persistence.file_store import FileStore  # noqa: E402
from app.schemas.lab import LabCreateRequest  # noqa: E402
from app.services.export_service import ExportService  # noqa: E402
from app.services.lab_service import LabService  # noqa: E402
from app.services.profile_service import DOPANTS, PROFILE_MATERIALS_DIR, SILICA, codoped_material  # noqa: E402
from app.services.project_service import ProjectService  # noqa: E402
from app.services.run_service import RunService  # noqa: E402

NA = 0.08
DN = NA**2 / (2 * SILICA["n"])
FRACTIONS = [0.0, 0.25, 0.5, 0.75, 1.0]
REPORT = ROOT / "tools" / "sbs_suppression_report.json"
SIM = {"project_name": "10/130 SBS suppression", "wavelength_nm": 1550.0, "em_modes": 20, "acoustic_modes": 60,
       "pump_mode": 0, "stokes_mode": 0, "advanced": {"solve_cladding_radius_um": 25.0}}
report: dict = {"started": time.strftime("%Y-%m-%d %H:%M:%S"), "na": NA, "delta_n": DN, "designs": {}, "experiments": {}}


def say(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def save() -> None:
    REPORT.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")


def material_for(fraction: float) -> tuple[str, dict]:
    dn_rel = DN / SILICA["n"]
    w_al = fraction * dn_rel / DOPANTS["Al2O3"]["dn_rel_per_wt"]
    w_ge = (1 - fraction) * dn_rel / DOPANTS["GeO2"]["dn_rel_per_wt"]
    name = f"core10_130_Al{int(round(fraction * 100)):03d}"
    mat = codoped_material(name, {"GeO2": w_ge, "Al2O3": w_al},
                           comment=f"10/130 core, NA {NA}: {fraction:.0%} of the index step from Al2O3 (Li et al. 2007 Al/Ge co-doping).")
    return name, {"fraction_al": fraction, "wt_GeO2": round(w_ge, 3), "wt_Al2O3": round(w_al, 3), "index": mat["Re_n"],
                  "v_longitudinal_m_s": round(math.sqrt(mat["c_11"] / mat["s"]), 1),
                  "v_cladding_m_s": round(math.sqrt(SILICA["c11"] / SILICA["rho"]), 1), "material": mat}


def geometry(core_material: str) -> dict:
    return {"name": "10/130 fibre", "type": "concentric_circular_fiber", "layers": [
        {"id": "core", "name": "Core", "material_id": core_material, "radius_um": 5.0, "color": "#f97316", "visible": True},
        {"id": "cladding", "name": "Cladding", "material_id": "silica_fused", "radius_um": 65.0, "color": "#6058ff", "visible": True}]}


def lab_rows(labs: LabService, runs: RunService, lab_id: str) -> dict:
    t = time.time()
    while labs.get_lab(lab_id).status in ("queued", "running", "cancelling"):
        time.sleep(3)
    lab = labs.get_lab(lab_id)
    rows = []
    for rid in lab.run_ids:
        run = runs.get_run(rid)
        entry = {"run_id": rid, "status": run.status, "error": run.error, "summary": run.summary,
                 "core_material": run.geometry.layers[0].material_id,
                 "solve_radius": run.simulation.advanced.get("solve_cladding_radius_um")}
        if run.status == "done":
            result = json.loads(Path(run.result_path).read_text())
            scan = result.get("acoustic_scan", {})
            entry["summed_spectrum"] = scan.get("summed_spectrum")
            entry["windows"] = scan.get("windows")
            entry["prescan"] = scan.get("prescan")
            entry["warnings"] = result.get("warnings")
            entry["top_modes"] = sorted(({k: a[k] for k in ("frequency_ghz", "gain_total", "gain_pe", "gain_mb")} for a in result.get("acoustic_modes", [])), key=lambda a: -a["gain_total"])[:5]
            entry["acoustic_plots"] = [a["path"] for a in result.get("artifacts", []) if a.get("group") == "acoustic-fields" or "AC_mode" in a.get("name", "")][:3]
            entry["output_dir"] = run.output_dir
        rows.append(entry)
        s = run.summary
        say(f"  {entry['core_material']} r={entry['solve_radius']}: {run.status} spectrum_peak={s.get('spectrum_peak_gain')} "
            f"mode_peak={s.get('peak_gain_total')} f={s.get('spectrum_peak_frequency_ghz')} err={run.error}")
    return {"status": lab.status, "seconds": round(time.time() - t, 1), "rows": rows}


def main() -> None:
    ensure_workspace()
    PROFILE_MATERIALS_DIR.mkdir(parents=True, exist_ok=True)
    names = {}
    for f in FRACTIONS:
        name, info = material_for(f)
        (PROFILE_MATERIALS_DIR / f"{name}.json").write_text(json.dumps(info["material"], indent=2), encoding="utf-8")
        names[f] = name
        report["designs"][name] = {k: v for k, v in info.items() if k != "material"}
        say(f"{name}: {info['wt_GeO2']} wt% GeO2 + {info['wt_Al2O3']} wt% Al2O3, n={info['index']}, V_L={info['v_longitudinal_m_s']} m/s (cladding {info['v_cladding_m_s']})")
    install_studio_materials()
    save()

    store = FileStore()
    runs = RunService(store, ExportService(), ProjectService(store))
    labs = LabService(store, runs)
    say(f"NumBAT: {runs.adapter.status}")

    say("A: Al fraction sweep (25 um solve radius)")
    lab = labs.create_lab(LabCreateRequest(name="10/130 Al/Ge sweep", geometry=geometry(names[0.0]), simulation=SIM, max_workers=3,
                                           sweeps=[{"parameter": "layer:core:material", "values": [names[f] for f in FRACTIONS]}]))
    report["experiments"]["A_fraction_sweep"] = lab_rows(labs, runs, lab.id)
    save()

    say("B: truncation sensitivity for f=0 and f=1")
    lab = labs.create_lab(LabCreateRequest(name="10/130 truncation check", geometry=geometry(names[0.0]), simulation=SIM, max_workers=3,
                                           sweeps=[{"parameter": "layer:core:material", "values": [names[0.0], names[1.0]]},
                                                   {"parameter": "solve_cladding_radius", "values": [20, 35]}]))
    report["experiments"]["B_truncation"] = lab_rows(labs, runs, lab.id)
    report["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    save()
    say(f"Report written to {REPORT}")


if __name__ == "__main__":
    main()
