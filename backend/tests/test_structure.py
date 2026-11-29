"""Structure planning, mesh mapping, materials and the exported script."""
from __future__ import annotations

import ast
import json
import re

import pytest

from app.numbat_adapter.adapter import STUDIO_MATERIALS_DIR, install_studio_materials
from app.numbat_adapter.workflow import MATERIAL_ID_MAP, physics_warnings, plan_structure


def test_domain_is_padded_beyond_outer_layer(geometry, simulation):
    # domain_radius_um defaults to 62.5 == cladding radius, which NumBAT rejects.
    plan = plan_structure(geometry, simulation)
    assert plan["domain_radius_um"] > geometry.layers[-1].radius_um
    total_diameter_nm = plan["dims"]["inc_a_x"] + 2 * plan["dims"]["inc_b_x"]
    assert total_diameter_nm < plan["domain_nm"]


def test_layer_dimensions_are_core_diameter_and_ring_thickness(geometry, simulation):
    plan = plan_structure(geometry, simulation)
    assert plan["shape"] == "onion2"
    assert plan["dims"]["inc_a_x"] == pytest.approx(8200)  # 2 * 4.1 um
    assert plan["dims"]["inc_b_x"] == pytest.approx(58400)  # 62.5 - 4.1 um


def test_default_mesh_resolves_the_core(geometry, simulation):
    mesh = plan_structure(geometry, simulation)["mesh"]
    assert mesh["lc_bkg"] == pytest.approx(0.1)
    core_diameter_um = 8.2
    assert core_diameter_um / mesh["interface_element_um"] >= 10


def test_doubling_resolution_halves_element_sizes(geometry, simulation):
    coarse = plan_structure(geometry, simulation)["mesh"]
    fine_sim = simulation.model_copy(update={"mesh": simulation.mesh.model_copy(update={"radial_resolution": 240})})
    fine = plan_structure(geometry, fine_sim)["mesh"]
    assert fine["interface_element_um"] == pytest.approx(coarse["interface_element_um"] / 2, rel=0.01)
    assert fine["background_element_um"] == pytest.approx(coarse["background_element_um"] / 2, rel=0.01)


def _load_material(name):
    text = (STUDIO_MATERIALS_DIR / f"{name}.json").read_text()
    return json.loads(re.sub(r"//.*\n", "\n", text))


@pytest.mark.parametrize("gui_id", ["fluorine_doped_silica", "polyimide_coating"])
def test_studio_materials_exist_and_are_isotropic(gui_id):
    name = MATERIAL_ID_MAP[gui_id]
    data = _load_material(name)
    assert data["material_name"] == name
    assert data["crystal_class"] == "Isotropic"
    # isotropic solid: c11 - c12 = 2 c44
    assert data["c_11"] - data["c_12"] == pytest.approx(2 * data["c_44"], rel=0.01)


def test_fluorine_silica_has_lower_index_and_velocity_than_silica():
    f = _load_material(MATERIAL_ID_MAP["fluorine_doped_silica"])
    assert f["Re_n"] < 1.444
    assert (f["c_11"] / f["s"]) ** 0.5 < (78e9 / 2200) ** 0.5


def test_install_studio_materials_copies_and_is_idempotent(tmp_path):
    first = install_studio_materials(tmp_path)
    assert sorted(first) == sorted(p.name for p in STUDIO_MATERIALS_DIR.glob("*.json"))
    assert install_studio_materials(tmp_path) == []


def test_cross_polarised_modes_are_flagged(geometry, simulation):
    assert not any("Stokes mode" in w for w in physics_warnings(geometry, simulation))
    crossed = simulation.model_copy(update={"stokes_mode": 1})
    assert any("Stokes mode 1" in w for w in physics_warnings(geometry, crossed))


def test_exported_script_is_valid_python_and_uses_the_shared_plan(geometry, simulation):
    from app.services.export_service import ExportService

    script = ExportService().render_script(geometry, simulation)
    ast.parse(script)
    plan = plan_structure(geometry, simulation)
    assert repr(plan["domain_nm"]) in script
    assert "SiO2GeO2_smf28" in script
    assert "set_outdir" in script


def test_neff_guess_sits_between_core_and_cladding(simulation):
    from app.numbat_adapter.workflow import n_eff_guess

    guess = n_eff_guess([1.4498, 1.444], simulation)
    assert 1.444 < guess < 1.4498
    override = simulation.model_copy(update={"advanced": {"n_eff_guess": 1.446}})
    assert n_eff_guess([1.4498, 1.444], override) == 1.446


def test_cladding_truncation(geometry, simulation):
    from app.numbat_adapter.workflow import solve_geometry

    assert solve_geometry(geometry, simulation) is geometry
    truncated = simulation.model_copy(update={"advanced": {"solve_cladding_radius_um": 20}})
    solved = solve_geometry(geometry, truncated)
    assert [layer.radius_um for layer in solved.layers] == [4.1, 20]
    plan = plan_structure(geometry, truncated)
    assert plan["cladding_truncated"] and plan["solve_outer_radius_um"] == 20
    assert plan["domain_radius_um"] < 62.5
    assert any("truncated" in w for w in physics_warnings(geometry, truncated))
    with pytest.raises(ValueError):
        solve_geometry(geometry, simulation.model_copy(update={"advanced": {"solve_cladding_radius_um": 3}}))


def test_full_thick_cladding_is_flagged(geometry, simulation):
    assert any("Full cladding" in w for w in physics_warnings(geometry, simulation))


def test_acoustic_scan_finds_mode_outside_first_window(simulation):
    """Fake solver: each solve returns 10 modes 1 MHz apart around the shift;
    the only strong mode sits 9 MHz above the core-velocity estimate, outside
    the first window -- the situation the real convergence check exposed."""
    import math

    import numpy as np

    from app.numbat_adapter.workflow import _scan_acoustic_band

    q = 1.17e7
    v_core, v_clad = 5914.0, 5954.0
    f_core = q * v_core / (2 * math.pi)
    f_guided = f_core + 9e6

    class Mat:
        def __init__(self, v):
            self.v = v

        def Vac_longitudinal(self):
            return self.v

    class Materials:
        def make_material(self, name):
            return Mat({"core": v_core, "clad": v_clad}[name])

    class SimAC:
        def __init__(self, shift):
            self.freqs = shift + (np.arange(10) - 4.5) * 1e6

        def nu_AC_all(self):
            return self.freqs.astype(complex)

    class Box:
        def __init__(self, sim_ac):
            self.sim_AC = sim_ac

        def gain_total_all(self):
            return np.where(np.abs(self.sim_AC.freqs - f_guided) < 0.5e6, 0.8, 1e-6).astype(complex)

    class Wguide:
        calls = 0

        def calc_AC_modes(self, n, q_ac, EM_sim=None, shift_Hz=None):
            Wguide.calls += 1
            return SimAC(shift_Hz)

    class Integration:
        @staticmethod
        def get_gains_and_qs(em, st, sim_ac, q_ac, **kwargs):
            return Box(sim_ac)

    plan = {"materials": {"material_bkg": "vac", "material_a": "core", "material_b": "clad"}}
    box, scan = _scan_acoustic_band(Wguide(), Integration, Materials(), plan, None, None, q, simulation)
    assert np.max(np.abs(box.gain_total_all())) == 0.8
    assert len(scan["windows"]) >= 2
    assert scan["windows"][0]["peak_gain"] < 0.8

    single = simulation.model_copy(update={"advanced": {"ac_scan_max_windows": 1}})
    box1, scan1 = _scan_acoustic_band(Wguide(), Integration, Materials(), plan, None, None, q, single)
    assert len(scan1["windows"]) == 1 and not scan1["band_covered"]
