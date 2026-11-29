from __future__ import annotations

import copy
import importlib
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from app.schemas.geometry import FiberGeometry
from app.schemas.simulation import SimulationConfig


MATERIAL_ID_MAP = {
    "air": "Vacuum",
    "silica_fused": "SiO2_2016_Smith",
    "germania_doped_silica": "SiO2GeO2_smf28",
    "fluorine_doped_silica": "SiO2_2016_Smith",
    # The GUI historically exposed a friendly coating alias. NumBAT ships PMMA,
    # not a native "polyimide_coating" material file, so we map it here until
    # a dedicated polyimide material is added to the local material library.
    "polyimide_coating": "PMMA",
}

DEFAULT_OUTPUT_OPTIONS = {
    "em_mode_heatmaps_e": True,
    "em_mode_heatmaps_h": False,
    "ac_mode_heatmaps": True,
    "ac_mode_cuts_1d": False,
    "gain_spectrum_linear": True,
    "gain_spectrum_log": True,
    "gain_spectrum_db": True,
    "gain_spectrum_zoom": True,
    "export_spectrum_csv": True,
    "write_em_field_data": False,
    "write_ac_field_data": False,
}


def _resolve_material(materials_module: Any, material_id: str) -> Any:
    actual_id = MATERIAL_ID_MAP.get(material_id, material_id)
    return copy.deepcopy(materials_module.make_material(actual_id))


def _shape_for_layers(layer_count: int) -> str:
    if layer_count == 1:
        return "circular"
    if layer_count == 2:
        return "onion2"
    if layer_count == 3:
        return "onion3"
    return "onion"


def _build_structure_kwargs(materials_module: Any, geometry: FiberGeometry, simulation: SimulationConfig) -> tuple[str, dict[str, Any]]:
    layers = geometry.layers
    shape = _shape_for_layers(len(layers))
    kwargs: dict[str, Any] = {
        "material_bkg": _resolve_material(materials_module, "air"),
        "lc_bkg": 0.1,
        "lc_refine_2": max(0.75, simulation.mesh.boundary_padding_um / 4),
        "material_a": _resolve_material(materials_module, layers[0].material_id),
        "inc_a_x": layers[0].radius_um * 2000,
    }
    if shape == "circular":
        kwargs["lc_refine_1"] = max(0.75, simulation.mesh.boundary_padding_um / 4)
    suffixes = "bcdefghijklmno"
    previous_radius = layers[0].radius_um
    for index, layer in enumerate(layers[1:]):
        suffix = suffixes[index]
        kwargs[f"material_{suffix}"] = _resolve_material(materials_module, layer.material_id)
        kwargs[f"inc_{suffix}_x"] = (layer.radius_um - previous_radius) * 1000
        previous_radius = layer.radius_um
    return shape, kwargs


def _effective_domain_radius_um(geometry: FiberGeometry, simulation: SimulationConfig) -> float:
    outer_radius_um = geometry.layers[-1].radius_um
    padding_um = max(simulation.mesh.boundary_padding_um, outer_radius_um * 0.15, 0.5)
    minimum_domain_radius_um = outer_radius_um + padding_um
    return max(simulation.domain_radius_um, minimum_domain_radius_um)


def _output_options(simulation: SimulationConfig) -> dict[str, bool]:
    configured = simulation.advanced.get("outputs", {})
    if not isinstance(configured, dict):
        configured = {}
    return {
        key: bool(configured.get(key, default))
        for key, default in DEFAULT_OUTPUT_OPTIONS.items()
    }


def _build_gain_spectrum(
    sim_ac: Any,
    gain_box: Any,
    freq_min_hz: float,
    freq_max_hz: float,
    *,
    num_points: int = 4000,
) -> dict[str, Any]:
    nu_grid = np.linspace(freq_min_hz, freq_max_hz, num_points)
    nu_modes = np.real(np.asarray(sim_ac.nu_AC_all(), dtype=complex))
    linewidth = np.asarray(gain_box.linewidth_Hz_all(), dtype=float) / 2.0
    total_modes = np.abs(np.real(np.asarray(gain_box.gain_total_all(), dtype=complex)))
    pe_modes = np.abs(np.real(np.asarray(gain_box.gain_PE_all(), dtype=complex)))
    mb_modes = np.abs(np.real(np.asarray(gain_box.gain_MB_all(), dtype=complex)))

    total = np.zeros_like(nu_grid)
    pe = np.zeros_like(nu_grid)
    mb = np.zeros_like(nu_grid)

    markers: list[dict[str, float | int]] = []
    for idx, nu0 in enumerate(nu_modes):
        if not freq_min_hz < nu0 < freq_max_hz:
            continue
        half_lw = max(float(linewidth[idx]), 1.0)
        lorentz = half_lw**2 / (half_lw**2 + (nu_grid - nu0) ** 2)
        total += float(total_modes[idx]) * lorentz
        pe += float(pe_modes[idx]) * lorentz
        mb += float(mb_modes[idx]) * lorentz
        markers.append(
            {
                "mode": idx,
                "frequency_ghz": round(float(nu0) * 1e-9, 6),
                "gain_total": round(float(total_modes[idx]), 9),
                "gain_pe": round(float(pe_modes[idx]), 9),
                "gain_mb": round(float(mb_modes[idx]), 9),
            }
        )

    return {
        "frequency_ghz": [round(float(value) * 1e-9, 6) for value in nu_grid],
        "total": [float(value) for value in total],
        "photoelastic": [float(value) for value in pe],
        "moving_boundary": [float(value) for value in mb],
        "markers": markers,
    }


def _collect_artifacts(output_dir: Path) -> list[dict[str, str]]:
    artifacts: list[dict[str, str]] = []
    supported_ext = {".png", ".pdf", ".csv", ".txt", ".npz"}
    for path in sorted(output_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in supported_ext:
            continue
        relative = path.relative_to(output_dir)
        suffix = path.suffix.lower()
        kind = {
            ".png": "image",
            ".pdf": "document",
            ".csv": "table",
            ".txt": "table",
            ".npz": "binary",
        }.get(suffix, "file")
        group = relative.parts[0] if len(relative.parts) > 1 else "root"
        artifacts.append(
            {
                "name": path.name,
                "path": relative.as_posix(),
                "kind": kind,
                "group": group,
            }
        )
    return artifacts


def _generate_numbat_artifacts(
    sim_em: Any,
    sim_ac: Any,
    gain_box: Any,
    output_dir: Path,
    options: dict[str, bool],
) -> tuple[list[dict[str, str]], list[str]]:
    em_mode_indices = list(range(min(6, len(sim_em.neff_all()))))
    gain_values = np.abs(np.real(np.asarray(gain_box.gain_total_all(), dtype=complex)))
    acoustic_indices = np.argsort(gain_values)[::-1][: min(10, len(gain_values))]
    acoustic_mode_indices = sorted({int(index) for index in acoustic_indices.tolist()})
    warnings: list[str] = []

    def safe_generate(label: str, callback: Any) -> None:
        try:
            callback()
        except Exception as exc:
            message = f"{label} generation skipped: {exc}"
            warnings.append(message)
            print(f"Artifact generation warning: {message}")

    if em_mode_indices and options["em_mode_heatmaps_e"]:
        safe_generate("EM electric field plots", lambda: sim_em.plot_modes(mode_indices=em_mode_indices, field_type="EM_E", prefix="em_e"))
    if em_mode_indices and options["em_mode_heatmaps_h"]:
        safe_generate("EM magnetic field plots", lambda: sim_em.plot_modes(mode_indices=em_mode_indices, field_type="EM_H", prefix="em_h"))
    if em_mode_indices and options["write_em_field_data"]:
        safe_generate(
            "EM raw field export",
            lambda: sim_em.write_modes(prefix="em_field_data", mode_indices=em_mode_indices, field_type="EM_E"),
        )

    if acoustic_mode_indices and options["ac_mode_heatmaps"]:
        safe_generate(
            "Acoustic field plots",
            lambda: sim_ac.plot_modes(mode_indices=acoustic_mode_indices, prefix="acoustic", quiver_points=20, colorbar=True),
        )
    if acoustic_mode_indices and options["ac_mode_cuts_1d"]:
        active_indices = acoustic_mode_indices[: min(4, len(acoustic_mode_indices))]
        safe_generate("Acoustic x-cut plots", lambda: sim_ac.plot_modes_1D("x", 0.0, mode_indices=active_indices, prefix="acoustic_xcut"))
        safe_generate("Acoustic y-cut plots", lambda: sim_ac.plot_modes_1D("y", 0.0, mode_indices=active_indices, prefix="acoustic_ycut"))
        safe_generate(
            "Acoustic diagonal-cut plots",
            lambda: sim_ac.plot_modes_1D("line", (-1, 1), (1, 1), mode_indices=active_indices, prefix="acoustic_diagcut"),
        )
    if acoustic_mode_indices and options["write_ac_field_data"]:
        safe_generate("Acoustic raw field export", lambda: sim_ac.write_modes(prefix="ac_field_data", mode_indices=acoustic_mode_indices))

    nu_modes = np.real(np.asarray(sim_ac.nu_AC_all(), dtype=complex))
    linewidth = np.asarray(gain_box.linewidth_Hz_all(), dtype=float)
    if len(nu_modes) > 0:
        span = max(float(np.max(nu_modes) - np.min(nu_modes)), 0.2e9)
        pad = max(span * 0.2, 0.25e9)
        freq_min = max(0.0, float(np.min(nu_modes) - pad))
        freq_max = float(np.max(nu_modes) + pad)
        save_txt = options["export_spectrum_csv"]
        if options["gain_spectrum_linear"]:
            safe_generate(
                "Linear gain spectrum",
                lambda: gain_box.plot_spectra(freq_min=freq_min, freq_max=freq_max, save_txt=save_txt, prefix="spectra_linear"),
            )
        if options["gain_spectrum_log"]:
            safe_generate(
                "Log gain spectrum",
                lambda: gain_box.plot_spectra(freq_min=freq_min, freq_max=freq_max, logy=True, save_txt=save_txt, prefix="spectra_log"),
            )
        if options["gain_spectrum_db"]:
            safe_generate(
                "dB gain spectrum",
                lambda: gain_box.plot_spectra(freq_min=freq_min, freq_max=freq_max, dB=True, save_txt=save_txt, prefix="spectra_db"),
            )

        peak_index = int(np.argmax(gain_values)) if len(gain_values) else 0
        peak_frequency = float(nu_modes[peak_index])
        peak_window = max(float(linewidth[peak_index]) * 20.0 if len(linewidth) > peak_index else 0.0, 0.1e9)
        if options["gain_spectrum_zoom"]:
            safe_generate(
                "Zoomed gain spectrum",
                lambda: gain_box.plot_spectra(
                    freq_min=max(0.0, peak_frequency - peak_window),
                    freq_max=peak_frequency + peak_window,
                    dB=options["gain_spectrum_db"],
                    logy=options["gain_spectrum_log"],
                    save_txt=save_txt,
                    prefix="spectra_zoom",
                ),
            )

    return _collect_artifacts(output_dir), warnings


def _run_true_numbat(adapter: Any, geometry: FiberGeometry, simulation: SimulationConfig, output_dir: Path) -> dict[str, Any]:
    numbat = adapter.module()
    materials_module = importlib.import_module("materials")
    integration = importlib.import_module("integration")

    output_dir.mkdir(parents=True, exist_ok=True)
    effective_domain_radius_um = _effective_domain_radius_um(geometry, simulation)
    domain_nm = effective_domain_radius_um * 2000
    shape, kwargs = _build_structure_kwargs(materials_module, geometry, simulation)
    # NumBAT keeps a process-wide singleton, so later runs must explicitly reset
    # both output prefix and directory or artifacts can leak into an older run.
    nbapp = numbat.NumBATApp()
    nbapp.set_outprefix(simulation.project_name.replace(" ", "_"))
    nbapp.set_outdir(str(output_dir))
    wguide = nbapp.make_structure(shape, domain_nm, domain_nm, **kwargs)

    material_indices = [float(_resolve_material(materials_module, layer.material_id).refindex_n.real) for layer in geometry.layers]
    n_eff_guess = max(material_indices) - 0.01
    sim_em = wguide.calc_EM_modes(simulation.em_modes, simulation.wavelength_nm, n_eff=n_eff_guess)
    sim_stokes = sim_em.clone_as_backward_modes()
    q_ac = float((sim_em.kz_EM(simulation.pump_mode) - sim_stokes.kz_EM(simulation.stokes_mode)).real)
    core_material = _resolve_material(materials_module, geometry.layers[0].material_id)
    shift_hz = abs(q_ac * core_material.Vac_longitudinal() / (2 * math.pi))
    gain_box = integration.get_gains_and_qs(
        sim_em,
        sim_stokes,
        wguide.calc_AC_modes(simulation.acoustic_modes, q_ac, EM_sim=sim_em, shift_Hz=shift_hz),
        q_ac,
        EM_mode_index_pump=simulation.pump_mode,
        EM_mode_index_Stokes=simulation.stokes_mode,
        AC_mode_index="All",
        fixed_Q=simulation.advanced.get("fixed_q", 1000),
    )
    sim_ac = gain_box.sim_AC
    output_options = _output_options(simulation)
    total_gains = np.abs(np.real(np.asarray(gain_box.gain_total_all(), dtype=complex)))
    pe_gains = np.abs(np.real(np.asarray(gain_box.gain_PE_all(), dtype=complex)))
    mb_gains = np.abs(np.real(np.asarray(gain_box.gain_MB_all(), dtype=complex)))
    q_factors = np.real(np.asarray(gain_box.Q_factor_all(), dtype=complex))
    linewidth_hz = np.real(np.asarray(gain_box.linewidth_Hz_all(), dtype=complex))
    alpha_values = np.real(np.asarray(gain_box.alpha_all(), dtype=complex))

    mode_rows = []
    for idx, (neff, kz) in enumerate(zip(sim_em.neff_all(), sim_em.kz_EM_all(), strict=False)):
        mode_rows.append(
            {
                "mode": idx,
                "effective_index": round(float(neff.real), 8),
                "beta_per_m": round(float(kz.real), 6),
                "gain_total": round(float(total_gains[idx]), 9) if idx < len(total_gains) else 0.0,
            }
        )

    acoustic_rows = []
    for idx, nu in enumerate(sim_ac.nu_AC_all()):
        acoustic_rows.append(
            {
                "mode": idx,
                "frequency_hz": round(float(nu.real), 6),
                "frequency_ghz": round(float(nu.real) * 1e-9, 6),
                "gain_total": round(float(total_gains[idx]), 9) if idx < len(total_gains) else 0.0,
                "gain_pe": round(float(pe_gains[idx]), 9) if idx < len(pe_gains) else 0.0,
                "gain_mb": round(float(mb_gains[idx]), 9) if idx < len(mb_gains) else 0.0,
                "q_factor": round(float(q_factors[idx]), 6) if idx < len(q_factors) else 0.0,
                "linewidth_hz": round(float(linewidth_hz[idx]), 6) if idx < len(linewidth_hz) else 0.0,
                "alpha": round(float(alpha_values[idx]), 6) if idx < len(alpha_values) else 0.0,
            }
        )

    peak_row = max(acoustic_rows, key=lambda item: abs(item["gain_total"]))
    nu_modes = np.real(np.asarray(sim_ac.nu_AC_all(), dtype=complex))
    span = max(float(np.max(nu_modes) - np.min(nu_modes)), 0.2e9) if len(nu_modes) else 0.2e9
    pad = max(span * 0.2, 0.25e9)
    spectra = _build_gain_spectrum(sim_ac, gain_box, max(0.0, float(np.min(nu_modes) - pad)), float(np.max(nu_modes) + pad))
    peak_index = int(np.argmax(total_gains)) if len(total_gains) else 0
    peak_frequency = float(nu_modes[peak_index]) if len(nu_modes) else 0.0
    peak_window = max(float(linewidth_hz[peak_index]) * 20.0 if len(linewidth_hz) > peak_index else 0.0, 0.1e9)
    spectra_zoom = _build_gain_spectrum(
        sim_ac,
        gain_box,
        max(0.0, peak_frequency - peak_window),
        peak_frequency + peak_window,
        num_points=3000,
    )
    try:
        artifacts, artifact_warnings = _generate_numbat_artifacts(sim_em, sim_ac, gain_box, output_dir, output_options)
    except Exception as exc:
        print(f"Artifact generation warning: {exc}")
        artifacts = _collect_artifacts(output_dir)
        artifact_warnings = [f"Artifact collection fell back after a plotting failure: {exc}"]

    return {
        "engine": "numbat-local",
        "timestamp": datetime.now(UTC).isoformat(),
        "summary": {
            "geometry_name": geometry.name,
            "outer_radius_um": geometry.layers[-1].radius_um,
            "domain_radius_um": effective_domain_radius_um,
            "wavelength_nm": simulation.wavelength_nm,
            "em_mode_count": len(mode_rows),
            "acoustic_mode_count": len(acoustic_rows),
            "peak_gain_total": peak_row["gain_total"],
            "peak_gain_pe": peak_row["gain_pe"],
            "peak_gain_mb": peak_row["gain_mb"],
            "dominant_acoustic_frequency_ghz": peak_row["frequency_ghz"],
            "q_ac_per_m": q_ac,
        },
        "geometry_summary": [
            {
                "layer": layer.name,
                "material_id": layer.material_id,
                "radius_um": layer.radius_um,
            }
            for layer in geometry.layers
        ],
        "simulation_summary": {
            "project_name": simulation.project_name,
            "wavelength_nm": simulation.wavelength_nm,
            "pump_mode": simulation.pump_mode,
            "stokes_mode": simulation.stokes_mode,
            "em_modes_requested": simulation.em_modes,
            "acoustic_modes_requested": simulation.acoustic_modes,
            "domain_radius_um": effective_domain_radius_um,
            "output_options": output_options,
        },
        "modes": mode_rows,
        "acoustic_modes": acoustic_rows,
        "plots": {
            "effective_index": {
                "x": [int(item["mode"]) for item in mode_rows],
                "y": [float(item["effective_index"]) for item in mode_rows],
            },
            "beta": {
                "x": [int(item["mode"]) for item in mode_rows],
                "y": [float(item["beta_per_m"]) for item in mode_rows],
            },
            "acoustic_frequency": {
                "x": [int(item["mode"]) for item in acoustic_rows],
                "y": [float(item["frequency_ghz"]) for item in acoustic_rows],
            },
            "acoustic_gain_components": {
                "x": [int(item["mode"]) for item in acoustic_rows],
                "total": [float(item["gain_total"]) for item in acoustic_rows],
                "photoelastic": [float(item["gain_pe"]) for item in acoustic_rows],
                "moving_boundary": [float(item["gain_mb"]) for item in acoustic_rows],
            },
            "gain_spectra": spectra,
            "gain_spectra_zoom": spectra_zoom,
        },
        "sweep_rows": [{"parameter": sweep.parameter, "value": value, "metric": None} for sweep in simulation.sweeps for value in sweep.values],
        "artifacts": artifacts,
        "artifact_warnings": artifact_warnings,
    }


def run_numbat_workflow(adapter: Any, geometry: FiberGeometry, simulation: SimulationConfig, output_dir: Path | None = None) -> dict[str, Any]:
    if adapter.available:
        return _run_true_numbat(adapter, geometry, simulation, output_dir or Path.cwd())

    outer_radius = geometry.layers[-1].radius_um
    core_radius = geometry.layers[0].radius_um
    refractive_hint = 1.444 + min(core_radius / max(outer_radius, 1.0), 0.02)
    acoustic_base = 8.5 + (simulation.acoustic_modes * 0.31)
    mode_rows = []
    for idx in range(simulation.em_modes):
        effective_index = refractive_hint - idx * 0.00042
        beta = (2 * math.pi / (simulation.wavelength_nm * 1e-3)) * effective_index
        mode_rows.append(
            {
                "mode": idx,
                "effective_index": round(effective_index, 6),
                "beta_per_mm": round(beta, 6),
                "gain_peak_db": round(13.2 - idx * 0.9 + core_radius * 0.08, 3),
            }
        )
    sweep_rows = []
    for sweep in simulation.sweeps:
        for value in sweep.values:
            sweep_rows.append(
                {
                    "parameter": sweep.parameter,
                    "value": value,
                    "metric": round((len(str(value)) + outer_radius) * 0.17, 4),
                }
            )
    return {
        "engine": "synthetic-fallback",
        "timestamp": datetime.now(UTC).isoformat(),
        "summary": {
            "geometry_name": geometry.name,
            "outer_radius_um": outer_radius,
            "wavelength_nm": simulation.wavelength_nm,
            "em_mode_count": simulation.em_modes,
            "acoustic_mode_count": simulation.acoustic_modes,
            "peak_gain_db": round(mode_rows[0]["gain_peak_db"], 3),
            "dominant_acoustic_frequency_ghz": round(acoustic_base, 4),
        },
        "modes": mode_rows,
        "sweep_rows": sweep_rows,
        "artifacts": [
            {"name": "field_profile.png", "kind": "image"},
            {"name": "dispersion_table.csv", "kind": "table"},
        ],
    }
