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
