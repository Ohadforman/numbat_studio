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
    # Studio-supplied NumBAT material files (backend/app/data/numbat_materials),
    # installed into the vendored NumBAT material_data folder at startup.
    "fluorine_doped_silica": "SiO2F_1wt_NumBATStudio",
    "polyimide_coating": "Polyimide_Kapton_NumBATStudio",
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


# GUI materials that NumBAT has no native file for and that are currently
# substituted by a *different* material. Results using them are approximate.
APPROXIMATED_MATERIALS = {
    "fluorine_doped_silica": "1 wt% F-doped silica (n=1.4392, literature doping coefficients; check against your preform)",
    "polyimide_coating": "Kapton-type polyimide with photoelastic constants set to zero",
}


def _material_warnings(geometry: FiberGeometry) -> list[str]:
    warnings = []
    for layer in geometry.layers:
        if layer.material_id in APPROXIMATED_MATERIALS:
            warnings.append(
                f"Layer '{layer.name}': '{layer.material_id}' is simulated as {APPROXIMATED_MATERIALS[layer.material_id]}."
            )
    return warnings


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


def _effective_domain_radius_um(geometry: FiberGeometry, simulation: SimulationConfig, *, truncated: bool = False) -> float:
    outer_radius_um = geometry.layers[-1].radius_um
    padding_um = max(simulation.mesh.boundary_padding_um, outer_radius_um * 0.15, 0.5)
    minimum_domain_radius_um = outer_radius_um + padding_um
    if truncated:
        # The configured domain radius refers to the full fibre; the truncated
        # stack only needs its own padding.
        return minimum_domain_radius_um
    return max(simulation.domain_radius_um, minimum_domain_radius_um)


def mesh_parameters(geometry: FiberGeometry, simulation: SimulationConfig, domain_width_um: float) -> dict[str, float]:
    """Translate the GUI's ``radial_resolution`` into NumBAT/Gmsh mesh sizes.

    NumBAT's templates are normalised to a unit-width domain:
      * ``lc_bkg`` is the element size at the outer boundary as a *fraction of
        the domain width*;
      * ``lc_refine_N`` divides that size on the layer interfaces.
    Previously lc_bkg was fixed at 0.1 and lc_refine came from the boundary
    padding, which for a 125 um fibre gave ~7 um elements on an 8 um core.

    Here ``radial_resolution`` R sets both:
      * lc_bkg = 12 / R (R=120 -> 0.1, the old default far-field size)
      * interface size = smallest radial feature / (R / 10)
        (R=120 -> ~12 elements across the core diameter)
    Doubling R therefore roughly halves every element size, which is what a
    convergence study needs.
    """
    resolution = max(int(simulation.mesh.radial_resolution), 10)
    lc_bkg = min(max(12.0 / resolution, 0.01), 0.2)
    radii = [layer.radius_um for layer in geometry.layers]
    features = [2 * radii[0]] + [outer - inner for inner, outer in zip(radii, radii[1:])]
    # Floor at 2.5 um: a staircased measured profile has rings ~0.2 um thick,
    # and sizing elements from those would explode the mesh without
    # improving the (much smoother) fields.
    smallest_feature_um = max(min(features), 2.5)
    elements_across_feature = max(resolution / 10.0, 4.0)
    interface_size_um = smallest_feature_um / elements_across_feature
    background_size_um = lc_bkg * domain_width_um
    lc_refine = max(1.0, background_size_um / interface_size_um)
    return {
        "lc_bkg": round(lc_bkg, 6),
        "lc_refine": round(lc_refine, 4),
        "background_element_um": round(background_size_um, 4),
        "interface_element_um": round(min(interface_size_um, background_size_um), 4),
        "radial_resolution": resolution,
    }


def solve_geometry(geometry: FiberGeometry, simulation: SimulationConfig) -> FiberGeometry:
    """Geometry actually handed to NumBAT.

    ``advanced.solve_cladding_radius_um`` truncates the stack at that radius.
    A full 125 um silica cladding is a huge acoustic resonator: its modes are
    ~0.1 MHz apart near the Brillouin frequency, so a few dozen eigenmodes
    span only a couple of MHz and miss the core-guided acoustic mode. NumBAT's
    own SMF-28 SBS tutorial (sim-tut_18) likewise uses a much smaller cladding.
    The optical mode of a standard fibre has decayed to negligible levels
    within ~4-5 core radii, so a reduced cladding is a controlled approximation
    -- check it by sweeping the radius in the Lab.
    """
    radius = simulation.advanced.get("solve_cladding_radius_um")
    try:
        radius = float(radius) if radius not in (None, "") else None
    except (TypeError, ValueError):
        radius = None
    if radius is None or radius <= 0 or radius >= geometry.layers[-1].radius_um:
        return geometry
    layers = []
    previous = 0.0
    for layer in geometry.layers:
        if previous >= radius:
            break
        layers.append(layer.model_copy(update={"radius_um": min(layer.radius_um, radius)}))
        previous = layer.radius_um
    if len(layers) == 0 or radius <= geometry.layers[0].radius_um:
        raise ValueError("solve_cladding_radius_um must be larger than the core radius.")
    return geometry.model_copy(update={"layers": layers})


def n_eff_guess(layer_indices: list[float], simulation: SimulationConfig) -> float:
    """Shift for NumBAT's eigen-solver: guided core modes lie between the
    highest and the second-highest layer index, so aim at their midpoint
    (as NumBAT's SMF-28 tutorial does). The previous guess, n_max - 0.01,
    sat *below* the cladding index and returned cladding modes."""
    override = simulation.advanced.get("n_eff_guess")
    if override not in (None, ""):
        return float(override)
    distinct = sorted({round(n, 6) for n in layer_indices}, reverse=True)
    if len(distinct) >= 2:
        # Between the peak index and the outermost (cladding) layer: for a
        # step fibre this is the core/cladding midpoint; for a multi-ring
        # measured profile it stays below the fundamental, not between two rings.
        outer = layer_indices[-1]
        lower = outer if outer < distinct[0] else distinct[1]
        return 0.5 * (distinct[0] + lower)
    return distinct[0] - 0.01  # single rod in air: strongly guiding


def plan_structure(geometry: FiberGeometry, simulation: SimulationConfig) -> dict[str, Any]:
    """Everything make_structure needs, as plain data (no NumBAT import).

    Shared by the live workflow and the exported script so they cannot drift.
    """
    requested_outer_um = geometry.layers[-1].radius_um
    geometry = solve_geometry(geometry, simulation)
    layers = geometry.layers
    shape = _shape_for_layers(len(layers))
    domain_radius_um = _effective_domain_radius_um(geometry, simulation, truncated=geometry.layers[-1].radius_um < requested_outer_um)
    domain_nm = domain_radius_um * 2000
    mesh = mesh_parameters(geometry, simulation, domain_radius_um * 2)
    suffixes = "bcdefghijklmno"
    names = [MATERIAL_ID_MAP.get(layer.material_id, layer.material_id) for layer in layers]
    radii = [layer.radius_um for layer in layers]
    if shape == "onion":
        # NumBAT's general 'onion' template (4-15 rings) computes
        #   rad_k = (a1 + ... + a_k) / 2
        # so every ring parameter after the first acts as a DIAMETER increment,
        # unlike onion2/onion3 where it is the ring thickness. Passing the
        # thickness here (as before) made every ring half as thick as intended.
        # Unused slots default to 100 nm vacuum shells, which also bloat the
        # mesh, so we always fill all 15 slots by splitting the innermost layer
        # into identical sub-rings (tiny circles: negligible mesh cost).
        spare = 15 - len(radii)
        core_radius = radii[0]
        sub = [core_radius * (k + 1) / (spare + 1) for k in range(spare + 1)]
        radii = sub + radii[1:]
        names = [names[0]] * (spare + 1) + names[1:]
        ring_factor = 2.0
    else:
        ring_factor = 1.0
    dims: dict[str, float] = {"inc_a_x": radii[0] * 2000}  # diameter of the innermost circle [nm]
    materials = {"material_bkg": MATERIAL_ID_MAP["air"], "material_a": names[0]}
    for index in range(1, len(radii)):
        suffix = suffixes[index - 1]
        materials[f"material_{suffix}"] = names[index]
        dims[f"inc_{suffix}_x"] = (radii[index] - radii[index - 1]) * 1000 * ring_factor  # thickness (x2 for 'onion') [nm]
    mesh_kwargs = {"lc_bkg": mesh["lc_bkg"], "lc_refine_2": mesh["lc_refine"]}
    if shape == "circular":
        mesh_kwargs["lc_refine_1"] = mesh["lc_refine"]
    return {
        "shape": shape,
        "domain_radius_um": domain_radius_um,
        "domain_nm": domain_nm,
        "dims": dims,
        "materials": materials,
        "mesh_kwargs": mesh_kwargs,
        "mesh": mesh,
        "solve_outer_radius_um": layers[-1].radius_um,
        "cladding_truncated": layers[-1].radius_um < requested_outer_um,
        "layer_material_ids": [layer.material_id for layer in layers],
    }


def _build_structure_kwargs(materials_module: Any, geometry: FiberGeometry, simulation: SimulationConfig) -> tuple[str, dict[str, Any], dict[str, Any]]:
    plan = plan_structure(geometry, simulation)
    kwargs: dict[str, Any] = {key: copy.deepcopy(materials_module.make_material(name)) for key, name in plan["materials"].items()}
    kwargs.update(plan["dims"])
    kwargs.update(plan["mesh_kwargs"])
    return plan["shape"], kwargs, plan


def physics_warnings(geometry: FiberGeometry, simulation: SimulationConfig) -> list[str]:
    warnings = _material_warnings(geometry)
    solved = solve_geometry(geometry, simulation)
    if solved.layers[-1].radius_um < geometry.layers[-1].radius_um:
        warnings.append(
            f"Solved with the stack truncated at r = {solved.layers[-1].radius_um:g} um (geometry outer radius "
            f"{geometry.layers[-1].radius_um:g} um). Check sensitivity by sweeping solve_cladding_radius_um."
        )
    elif geometry.layers[-1].radius_um > 8 * geometry.layers[0].radius_um:
        warnings.append(
            "Full cladding solved: the acoustic spectrum of a thick cladding is extremely dense, so the requested "
            "acoustic modes may cover only a few MHz and miss the core-guided acoustic mode. Consider setting "
            "advanced.solve_cladding_radius_um (e.g. 4-5 core radii)."
        )
    if simulation.pump_mode != simulation.stokes_mode:
        warnings.append(
            f"Pump mode {simulation.pump_mode} and Stokes mode {simulation.stokes_mode} differ. In a circular fibre, modes 0 and 1 "
            "are normally the two polarisations of the fundamental mode, so this computes an intermodal / cross-polarised gain, "
            "which is usually far smaller than the standard backward-SBS gain (use Stokes mode = pump mode for that)."
        )
    return warnings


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


def _peak_gain(gain_box: Any) -> tuple[float, float]:
    gains = np.abs(np.real(np.asarray(gain_box.gain_total_all(), dtype=complex)))
    freqs = np.real(np.asarray(gain_box.sim_AC.nu_AC_all(), dtype=complex))
    if not len(gains):
        return 0.0, 0.0
    index = int(np.argmax(gains))
    return float(gains[index]), float(freqs[index])


def _scan_acoustic_band(
    wguide: Any,
    integration: Any,
    materials_module: Any,
    plan: dict[str, Any],
    sim_em: Any,
    sim_stokes: Any,
    q_ac: float,
    simulation: SimulationConfig,
    *,
    center_hz: float | None = None,
    max_windows: int | None = None,
) -> tuple[Any, dict[str, Any]]:
    """Find the strongest SBS acoustic mode by tiling the guided-acoustic band.

    A core-guided acoustic mode has a phase velocity between the slowest layer
    and the outer layer; for an anti-guiding core the relevant modes lie up to
    the fastest layer. We scan [q*V_min, q*V_max]/(2*pi).
    One shift-invert solve returns the N modes nearest its shift; on fine
    meshes those N modes can span only a few MHz, and the guided mode (e.g.
    the L01 of a fibre) may fall outside a window centred on the core
    velocity -- the mesh-convergence check exposed exactly that. So we step
    the shift through the band, compute gains per window, and keep the window
    with the highest peak gain. ``advanced.ac_scan_max_windows`` (default 8)
    caps the cost; 1 restores the single-solve behaviour.
    """
    velocities = [float(materials_module.make_material(name).Vac_longitudinal()) for key, name in plan["materials"].items() if key != "material_bkg"]
    f_lo = abs(q_ac) * min(velocities) / (2 * math.pi)
    # Up to the FASTEST layer, not just the cladding: in an acoustically
    # anti-guiding core (e.g. Al2O3 co-doping) the core is faster than the
    # cladding and the relevant modes lie between the two velocities.
    f_hi = abs(q_ac) * max(velocities) / (2 * math.pi)
    if max_windows is None:
        max_windows = int(simulation.advanced.get("ac_scan_max_windows", 8))
    max_windows = max(1, max_windows)
    fixed_q = simulation.advanced.get("fixed_q", 1000)
    windows: list[dict[str, Any]] = []
    best_box = None
    best_gain = -1.0
    shift = center_hz if center_hz is not None else f_lo
    offsets: list[float] = []
    collected: list[tuple[float, float, float]] = []  # (frequency Hz, total gain, linewidth Hz) from every window
    for window_index in range(max_windows):
        sim_ac = wguide.calc_AC_modes(simulation.acoustic_modes, q_ac, EM_sim=sim_em, shift_Hz=shift)
        box = integration.get_gains_and_qs(
            sim_em,
            sim_stokes,
            sim_ac,
            q_ac,
            EM_mode_index_pump=simulation.pump_mode,
            EM_mode_index_Stokes=simulation.stokes_mode,
            AC_mode_index="All",
            fixed_Q=fixed_q,
        )
        freqs = np.real(np.asarray(sim_ac.nu_AC_all(), dtype=complex))
        peak_gain, peak_freq = _peak_gain(box)
        try:
            gains_w = np.abs(np.real(np.asarray(box.gain_total_all(), dtype=complex)))
            widths_w = np.real(np.asarray(box.linewidth_Hz_all(), dtype=complex))
        except AttributeError:  # minimal fakes in tests
            gains_w = np.abs(np.real(np.asarray(box.gain_total_all(), dtype=complex)))
            widths_w = np.full(len(freqs), float(np.real(freqs.mean())) / float(simulation.advanced.get("fixed_q", 1000)) if len(freqs) else 0.0)
        collected.extend(zip(freqs.tolist(), gains_w.tolist(), widths_w.tolist()))
        windows.append(
            {
                "shift_ghz": round(shift * 1e-9, 6),
                "min_ghz": round(float(freqs.min()) * 1e-9, 6) if len(freqs) else None,
                "max_ghz": round(float(freqs.max()) * 1e-9, 6) if len(freqs) else None,
                "peak_gain": peak_gain,
                "peak_frequency_ghz": round(peak_freq * 1e-9, 6),
            }
        )
        print(f"Acoustic window {len(windows)}: shift {shift*1e-9:.4f} GHz, modes {windows[-1]['min_ghz']}-{windows[-1]['max_ghz']} GHz, peak gain {peak_gain:.4g} at {peak_freq*1e-9:.4f} GHz")
        if peak_gain > best_gain:
            best_gain, best_box = peak_gain, box
        if not len(freqs):
            break
        span = float(freqs.max()) - float(freqs.min())
        if span <= 0:
            break
        if center_hz is not None:
            # Centred refinement: alternate above/below the predicted frequency.
            if window_index == 0:
                step = 0.9 * span
                offsets = [sign * k * step for k in range(1, max_windows) for sign in (+1, -1)]
            if window_index >= len(offsets):
                break
            shift = center_hz + offsets[window_index]
            continue
        if f_hi <= f_lo:
            break
        top = float(freqs.max())
        if top >= f_hi:
            break
        shift = top + 0.45 * span  # next window starts roughly where this one ended
    covered_to = max((w["max_ghz"] or 0) for w in windows)
    summed = _summed_gain_spectrum(collected, dehybridize=bool(simulation.advanced.get("dehybridize", True)))
    scan = {
        "summed_spectrum": summed,
        "mode": "centred" if center_hz is not None else "band",
        "band_ghz": [round(f_lo * 1e-9, 6), round(f_hi * 1e-9, 6)],
        "windows": windows,
        # A centred refinement only needs to bracket the predicted mode.
        "band_covered": True if center_hz is not None else (covered_to * 1e9 >= f_hi or f_hi <= f_lo),
    }
    return best_box, scan


def _summed_gain_spectrum(modes: list[tuple[float, float, float]], step_hz: float = 0.25e6, dehybridize: bool = True) -> dict[str, Any]:
    """Sum of Lorentzian lines over every acoustic mode found in any window.

    The SBS threshold is set by the peak of the total gain spectrum, not by
    the single strongest mode: when the acoustic response is spread over
    several near-degenerate modes (weak guidance, measured profiles, or an
    acoustically anti-guiding core) the per-mode maximum is unstable while
    the summed peak is the physical quantity. Windows overlap, so modes
    closer than 1 kHz are de-duplicated.
    """
    if not modes:
        return {"peak_gain": 0.0, "peak_frequency_ghz": None, "fwhm_mhz": None, "frequency_ghz": [], "total": [], "mode_count": 0}
    unique: dict[int, tuple[float, float, float]] = {}
    for f, g, lw in modes:
        unique.setdefault(int(round(f / 1e3)), (f, g, lw))
    data = np.array(list(unique.values()), dtype=float)
    dehyb = None
    if dehybridize:
        data, dehyb = _dehybridize(data)
    f, g, lw = data[:, 0], data[:, 1], np.maximum(data[:, 2], 1.0)
    pad = 5 * float(np.max(lw))
    grid = np.arange(f.min() - pad, f.max() + pad, step_hz)
    half = lw / 2.0
    total = np.zeros_like(grid)
    for fi, gi, hi in zip(f, g, half):
        total += gi * hi**2 / (hi**2 + (grid - fi) ** 2)
    k = int(np.argmax(total))
    half_max = total[k] / 2.0
    left = k
    while left > 0 and total[left] > half_max:
        left -= 1
    right = k
    while right < len(total) - 1 and total[right] > half_max:
        right += 1
    fwhm_hz = float(grid[right] - grid[left]) if 0 < left and right < len(total) - 1 else None
    stride = max(1, len(grid) // 2000)
    return {
        "peak_gain": float(total[k]),
        "fwhm_mhz": round(fwhm_hz * 1e-6, 4) if fwhm_hz else None,
        "peak_frequency_ghz": round(float(grid[k]) * 1e-9, 6),
        "frequency_ghz": [round(float(x) * 1e-9, 6) for x in grid[::stride]],
        "total": [float(x) for x in total[::stride]],
        "mode_count": int(len(f)),
        "dehybridized": dehyb,
    }


def _dehybridize(data: np.ndarray, window_hz: float = 20e6) -> tuple[np.ndarray, dict[str, Any] | None]:
    """Undo core/cladding acoustic-mode hybridisation of the truncated domain.

    The finite cladding supports discrete modes. Near the core-guided (or
    leaky) acoustic resonance the solver returns mixtures u_i = a_i c + b_i d_i.
    Mixture i carries the fraction f_i of the core mode's acousto-optic
    coupling (coupling = peak gain x linewidth) and the perturbative viscous
    linewidth  G_i = f_i G_core + (1 - f_i) G_clad.  The cladding parts are an
    artefact (in a real fibre the coating absorbs cladding sound), so every
    mixture should radiate with the core linewidth:
        G_core = sum f_i (G_i - (1 - f_i) G_clad) / sum f_i^2
    We keep each mixture's frequency and coupling and give it G_core. For a
    near-degenerate pair this collapses to the single core line; for a leaky
    (anti-guided) resonance the spread of the box-mode frequencies, i.e. the
    leakage broadening, is preserved.  G_clad = median linewidth of modes with
    negligible coupling.
    """
    f, g, lw = data[:, 0], data[:, 1], np.maximum(data[:, 2], 1.0)
    coupling = g * lw
    if len(f) < 2 or float(coupling.max()) <= 0:
        return data, None
    top = int(np.argmax(coupling))
    idx = np.flatnonzero((np.abs(f - f[top]) <= window_hz) & (coupling >= 0.005 * coupling[top]))
    weak = coupling < 1e-3 * coupling[top]
    if int(weak.sum()) < 3:
        return data, {"applied": False, "cluster_modes": int(len(idx)), "reason": "no reference cladding modes"}
    g_clad = float(np.median(lw[weak]))
    f_all = coupling / float(coupling.sum())  # share of the core mode's coupling (cladding-only modes ~ 0)
    fr = f_all[idx]
    g_core = float(np.sum(fr * (lw[idx] - (1 - fr) * g_clad)) / np.sum(fr**2))
    g_core = min(max(g_core, float(lw[idx].min())), 2.5 * max(float(lw[idx].max()), g_clad))
    mixed = np.flatnonzero(~weak)  # every mode that carries core coupling radiates with the core linewidth
    if len(mixed) < 2:
        return data, {"applied": False, "cluster_modes": 1, "reason": "single clean mode"}
    out = data.copy()
    out[mixed, 2] = g_core
    out[mixed, 1] = coupling[mixed] / g_core
    fr = fr / float(fr.sum())
    spread = float(np.sqrt(np.sum(fr * (f[idx] - np.sum(fr * f[idx])) ** 2)))
    return out, {"applied": len(idx) > 1, "cluster_modes": int(len(idx)), "top_fraction": round(float(fr.max()), 4),
                 "linewidth_clad_mhz": round(g_clad * 1e-6, 3), "linewidth_core_mhz": round(g_core * 1e-6, 3),
                 "spread_mhz": round(spread * 1e-6, 3)}


def _mesh_nodes(wguide: Any) -> int | None:
    try:
        with open(wguide.mesh_mail_fname) as fh:
            return int(fh.readline().split()[0])
    except Exception:  # noqa: BLE001
        return None


def _build_waveguide(nbapp: Any, shape: str, domain_nm: float, kwargs: dict[str, Any], plan: dict[str, Any], node_budget: int | None = None) -> Any:
    """Build the NumBAT structure, coarsening the interface mesh when needed.

    * NumBAT exits when Gmsh produces more than its Fortran limit (150k nodes):
      coarsen and retry.
    * With a node budget (dataset runs), rebuild coarser until the mesh fits;
      node count scales ~ 1/h^2, so one correction usually suffices.
    """
    wguide = None
    for attempt in range(6):
        try:
            wguide = nbapp.make_structure(shape, domain_nm, domain_nm, **kwargs)
        except SystemExit:
            if attempt == 5:
                raise
            factor = 1.5
            print(f"Mesh build failed (likely node limit); coarsening x{factor}")
        else:
            nodes = _mesh_nodes(wguide)
            plan["mesh"]["nodes"] = nodes
            if not node_budget or nodes is None or nodes <= node_budget * 1.1:
                return wguide
            factor = min(max(math.sqrt(nodes / node_budget) * 1.05, 1.1), 3.0)
            print(f"Mesh has {nodes} nodes (budget {node_budget}); coarsening x{factor:.2f}")
        for key in ("lc_refine_1", "lc_refine_2"):
            if key in kwargs:
                kwargs[key] = max(1.0, kwargs[key] / factor)
        plan["mesh"]["coarsened_retries"] = plan["mesh"].get("coarsened_retries", 0) + 1
        plan["mesh"]["interface_element_um"] = round(plan["mesh"]["interface_element_um"] * factor, 4)
    return wguide


def _coarse_prescan(nbapp: Any, materials_module: Any, integration: Any, geometry: FiberGeometry, simulation: SimulationConfig, neff_seed: float) -> dict[str, Any] | None:
    """Locate the strongest acoustic mode on a coarse mesh.

    On a fine mesh the cladding's acoustic spectrum is resolved so densely
    that one shift-invert window spans only a few MHz, and scanning the whole
    guided band (hundreds of MHz) would take hours. A coarse mesh has a much
    sparser spectrum, so it can scan the whole band cheaply; validation on
    SMF-28 showed the strong mode's frequency agrees between meshes to ~5
    digits. The fine solve is then centred on that frequency.
    Disable with advanced.ac_prescan = false.
    """
    # Aim for ~0.7 um interface elements: the density at which one 60-mode
    # window spans tens of MHz (validated on SMF-28: R=120, 8.2 um core).
    radii = [layer.radius_um for layer in solve_geometry(geometry, simulation).layers]
    features = [2 * radii[0]] + [outer - inner for inner, outer in zip(radii, radii[1:])]
    feature_um = max(min(features), 2.5)
    adaptive = int(max(12, min(simulation.mesh.radial_resolution / 2, 10 * feature_um / 0.7)))
    coarse_r = int(simulation.advanced.get("ac_prescan_resolution", adaptive))
    if not simulation.advanced.get("ac_prescan", True) or simulation.mesh.radial_resolution <= coarse_r:
        return None
    try:
        coarse = simulation.model_copy(update={"mesh": simulation.mesh.model_copy(update={"radial_resolution": coarse_r})})
        shape, kwargs, plan = _build_structure_kwargs(materials_module, geometry, coarse)
        wguide = _build_waveguide(nbapp, shape, plan["domain_nm"], kwargs, plan)
        print(f"Coarse prescan (radial_resolution {coarse_r}) to locate the strongest acoustic mode")
        sim_em = wguide.calc_EM_modes(simulation.em_modes, simulation.wavelength_nm, n_eff=neff_seed)
        sim_stokes = sim_em.clone_as_backward_modes()
        q_ac = float((sim_em.kz_EM(simulation.pump_mode) - sim_stokes.kz_EM(simulation.stokes_mode)).real)
        box, scan = _scan_acoustic_band(
            wguide, integration, materials_module, plan, sim_em, sim_stokes, q_ac, coarse,
            max_windows=int(simulation.advanced.get("ac_prescan_windows", 24)),
        )
        peak_gain, peak_freq = _peak_gain(box)
        print(f"Coarse prescan: strongest mode {peak_gain:.4g} at {peak_freq*1e-9:.5f} GHz (band covered: {scan['band_covered']})")
        return {
            "resolution": coarse_r,
            "q_ac": abs(q_ac),
            "peak_frequency_hz": peak_freq,
            "peak_frequency_ghz": round(peak_freq * 1e-9, 6),
            "peak_gain": peak_gain,
            "band_covered": scan["band_covered"],
            "windows": len(scan["windows"]),
        }
    except (Exception, SystemExit) as exc:  # noqa: BLE001 - fall back to the plain band scan
        print(f"Coarse prescan failed ({exc}); falling back to a band scan on the fine mesh")
        return None


def register_inline_materials(materials_module: Any, definitions: dict[str, dict[str, Any]]) -> None:
    """Add material definitions to NumBAT's in-memory library.

    Dataset samples each carry their own glasses (simulation.advanced
    ["inline_materials"] = {name: NumBAT material JSON}); writing thousands of
    JSON files into material_data would slow every process start and collide
    between workers.
    """
    if not definitions:
        return
    materials_module.make_material("Vacuum")  # make sure the library exists
    library = materials_module.g_material_library
    for name, data in definitions.items():
        if name not in library._materials:
            library._materials[name] = materials_module.Material(dict(data, material_name=name), f"<inline:{name}>")


def _run_true_numbat(adapter: Any, geometry: FiberGeometry, simulation: SimulationConfig, output_dir: Path) -> dict[str, Any]:
    numbat = adapter.module()
    materials_module = importlib.import_module("materials")
    integration = importlib.import_module("integration")
    register_inline_materials(materials_module, simulation.advanced.get("inline_materials") or {})

    output_dir.mkdir(parents=True, exist_ok=True)
    shape, kwargs, plan = _build_structure_kwargs(materials_module, geometry, simulation)
    effective_domain_radius_um = plan["domain_radius_um"]
    domain_nm = plan["domain_nm"]
    # NumBAT keeps a process-wide singleton, so later runs must explicitly reset
    # both output prefix and directory or artifacts can leak into an older run.
    nbapp = numbat.NumBATApp()
    nbapp.set_outprefix(simulation.project_name.replace(" ", "_"))
    nbapp.set_outdir(str(output_dir))
    material_indices = [float(_resolve_material(materials_module, material_id).refindex_n.real) for material_id in plan["layer_material_ids"]]
    neff_seed = n_eff_guess(material_indices, simulation)

    estimate_info = None
    if simulation.advanced.get("ac_estimator", "scalar") == "scalar":
        try:
            from app.physics.scalar_modes import estimate as scalar_estimate

            layer_mats = [materials_module.make_material(MATERIAL_ID_MAP.get(m, m)) for m in plan["layer_material_ids"]]
            radii = [layer.radius_um for layer in solve_geometry(geometry, simulation).layers]
            estimate_info = scalar_estimate(
                radii,
                [float(m.refindex_n.real) for m in layer_mats],
                [float(m.Vac_longitudinal()) for m in layer_mats],
                [float(m.rho) for m in layer_mats],
                simulation.wavelength_nm,
            )
            print(f"Scalar estimate: n_eff {estimate_info['n_eff']:.6f}, Brillouin peak {estimate_info['bfs_hz']*1e-9:.5f} GHz")
        except Exception as exc:  # noqa: BLE001 - fall back to the coarse prescan
            print(f"Scalar estimator failed ({exc}); using the coarse prescan")
            estimate_info = None
    prescan = None if estimate_info else _coarse_prescan(nbapp, materials_module, integration, geometry, simulation, neff_seed)
    wguide = _build_waveguide(nbapp, shape, domain_nm, kwargs, plan, node_budget=simulation.advanced.get("mesh_node_budget"))
    print(f"EM solver seeded at n_eff = {neff_seed:.6f} (layer indices {material_indices})")
    sim_em = wguide.calc_EM_modes(simulation.em_modes, simulation.wavelength_nm, n_eff=neff_seed)
    sim_stokes = sim_em.clone_as_backward_modes()
    q_ac = float((sim_em.kz_EM(simulation.pump_mode) - sim_stokes.kz_EM(simulation.stokes_mode)).real)
    if estimate_info and math.isfinite(estimate_info["bfs_hz"]):
        # The scalar solve used its own q; rescale to NumBAT's vectorial q.
        center = estimate_info["bfs_hz"] * abs(q_ac) / estimate_info["q_per_m"]
        print(f"Fine acoustic solve centred at {center*1e-9:.5f} GHz from the scalar estimate")
        gain_box, acoustic_scan = _scan_acoustic_band(
            wguide, integration, materials_module, plan, sim_em, sim_stokes, q_ac, simulation,
            center_hz=center, max_windows=int(simulation.advanced.get("ac_refine_windows", 3)),
        )
    elif prescan and prescan.get("peak_frequency_hz"):
        center = prescan["peak_frequency_hz"] * abs(q_ac) / prescan["q_ac"]
        prescan["fine_center_ghz"] = round(center * 1e-9, 6)
        print(f"Fine acoustic solve centred at {center*1e-9:.5f} GHz from the coarse prescan")
        gain_box, acoustic_scan = _scan_acoustic_band(
            wguide, integration, materials_module, plan, sim_em, sim_stokes, q_ac, simulation,
            center_hz=center, max_windows=int(simulation.advanced.get("ac_refine_windows", 7)),
        )
    else:
        gain_box, acoustic_scan = _scan_acoustic_band(wguide, integration, materials_module, plan, sim_em, sim_stokes, q_ac, simulation)
    acoustic_scan["prescan"] = {k: v for k, v in (prescan or {}).items() if k != "q_ac"} or None
    acoustic_scan["estimator"] = (
        {"method": "scalar-1d", "n_eff": estimate_info["n_eff"], "bfs_ghz": estimate_info["bfs_hz"] * 1e-9, "q_per_m": estimate_info["q_per_m"]}
        if estimate_info else None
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

    guidance_warnings: list[str] = []
    if plan["mesh"].get("coarsened_retries"):
        guidance_warnings.append(
            f"The requested mesh exceeded NumBAT's node limit and was coarsened {plan['mesh']['coarsened_retries']}x "
            f"(interface element now ~{plan['mesh']['interface_element_um']} um). Treat mesh-convergence results accordingly."
        )
    if not acoustic_scan["band_covered"]:
        guidance_warnings.append(
            f"The acoustic scan covered up to {max((w['max_ghz'] or 0) for w in acoustic_scan['windows']):.4f} GHz of the guided band "
            f"{acoustic_scan['band_ghz'][0]:.4f}-{acoustic_scan['band_ghz'][1]:.4f} GHz. Increase acoustic modes or "
            "advanced.ac_scan_max_windows (or truncate the cladding) so the strongest mode is not missed."
        )
    pump_neff = float(sim_em.neff(simulation.pump_mode).real)
    outer_index = material_indices[-1]
    if len(material_indices) > 1 and pump_neff <= outer_index:
        guidance_warnings.append(
            f"Pump mode {simulation.pump_mode} has n_eff = {pump_neff:.6f}, not above the outer layer index {outer_index:.6f}: "
            "it is a cladding mode, not a core-guided mode. Gains for this run are not meaningful."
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
            "mesh_radial_resolution": plan["mesh"]["radial_resolution"],
            "mesh_interface_element_um": plan["mesh"]["interface_element_um"],
            "pump_n_eff": round(pump_neff, 7),
            "spectrum_peak_gain": acoustic_scan["summed_spectrum"]["peak_gain"],
            "spectrum_peak_frequency_ghz": acoustic_scan["summed_spectrum"]["peak_frequency_ghz"],
            "spectrum_fwhm_mhz": acoustic_scan["summed_spectrum"].get("fwhm_mhz"),
            "loss_model": "fixed_Q" if simulation.advanced.get("fixed_q", 1000) is not None else "material_viscosity",
            "solve_outer_radius_um": plan["solve_outer_radius_um"],
        },
        "mesh": plan["mesh"],
        "acoustic_scan": acoustic_scan,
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
        "artifacts": artifacts,
        "artifact_warnings": artifact_warnings,
        "is_synthetic": False,
        "warnings": guidance_warnings + physics_warnings(geometry, simulation),
    }


def run_numbat_workflow(adapter: Any, geometry: FiberGeometry, simulation: SimulationConfig, output_dir: Path | None = None) -> dict[str, Any]:
    if adapter.available:
        return _run_true_numbat(adapter, geometry, simulation, output_dir or Path.cwd())

    plan = plan_structure(geometry, simulation)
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
    return {
        "engine": "synthetic-fallback",
        "is_synthetic": True,
        "warnings": [
            "NumBAT is not importable in this Python environment, so these numbers are PLACEHOLDER values "
            "generated from simple formulas -- they are not a physical simulation. Do not use them for analysis.",
            *physics_warnings(geometry, simulation),
        ],
        "timestamp": datetime.now(UTC).isoformat(),
        "summary": {
            "geometry_name": geometry.name,
            "outer_radius_um": outer_radius,
            "wavelength_nm": simulation.wavelength_nm,
            "em_mode_count": simulation.em_modes,
            "acoustic_mode_count": simulation.acoustic_modes,
            "peak_gain_db": round(mode_rows[0]["gain_peak_db"], 3),
            "dominant_acoustic_frequency_ghz": round(acoustic_base, 4),
            "mesh_radial_resolution": plan["mesh"]["radial_resolution"],
            "mesh_interface_element_um": plan["mesh"]["interface_element_um"],
        },
        "mesh": plan["mesh"],
        "modes": mode_rows,
        "artifacts": [
            {"name": "field_profile.png", "kind": "image"},
            {"name": "dispersion_table.csv", "kind": "table"},
        ],
    }
