"""Measured-profile import: parsing, edge/centre detection, staircase, materials."""
from __future__ import annotations

import numpy as np
import pytest

from app.services import profile_service
from app.services.profile_service import build_from_profile, ring_material, staircase


def _analyser_file(core_dn=0.005, core_r=0.5, edge=8.0, offset=0.0006, oil=0.0029, shift=0.03):
    r = np.arange(-12.0, 12.0001, 0.005)
    rc = r - shift
    n = np.where(np.abs(rc) < edge, offset, oil)
    n = np.where(np.abs(rc) < core_r, offset + core_dn, n)
    lines = ["Scan Index Profile,Number of Points,%d" % len(r), "Preform ID,TEST_1,Diameter (mm),16", "Radius (mm),Refractive Index"]
    lines += [f"{a:.3f},{b:.6f}" for a, b in zip(r, n)]
    return "\n".join(lines)


def test_step_profile_is_recovered(tmp_path, monkeypatch):
    monkeypatch.setattr(profile_service, "PROFILE_MATERIALS_DIR", tmp_path / "profiles")
    monkeypatch.setattr(profile_service, "install_studio_materials", lambda: [])
    out = build_from_profile(_analyser_file(), name="test", fiber_diameter_um=125, rings=4)
    d = out["diagnostics"]
    assert d["detected_center"] == pytest.approx(0.03, abs=0.01)
    assert d["detected_edge_radius"] == pytest.approx(8.0, rel=0.01)
    assert d["peak_delta_n"] == pytest.approx(0.005, rel=0.02)
    layers = out["geometry"]["layers"]
    assert layers[-1]["radius_um"] == pytest.approx(62.5)
    # core radius 0.5 mm of an 8 mm preform -> 3.9 um in a 125 um fibre
    assert layers[0]["radius_um"] == pytest.approx(0.5 / 8.0 * 62.5, rel=0.05)
    assert out["materials"][0]["delta_n"] == pytest.approx(0.005, rel=0.03)
    assert out["materials"][-1]["delta_n"] == 0.0
    assert len(list((tmp_path / "profiles").glob("*.json"))) == len(layers)


def test_ring_material_matches_smf28_literature():
    # SMF-28 core: dn ~ 0.005 -> ~6 wt% GeO2 -> V_L ~ 5770 m/s (literature ~5760)
    m = ring_material("x", 0.005, cladding_index=1.444, velocity_scale=1.0)
    assert m["_dopant"] == "GeO2"
    assert 5.5 < m["_wt_percent"] < 6.8
    assert m["_v_longitudinal"] == pytest.approx(5770, abs=30)
    f = ring_material("y", -0.004, cladding_index=1.444, velocity_scale=1.0)
    assert f["_dopant"] == "F" and f["_v_longitudinal"] < 5954
    assert m["c_11"] - m["c_12"] == pytest.approx(2 * m["c_44"], rel=1e-3)


def test_staircase_finds_exact_steps():
    r = np.linspace(0, 10, 200)
    y = np.where(r < 3, 2.0, np.where(r < 6, 1.0, 0.0))
    steps = staircase(r, y, 3)
    assert [round(v, 6) for _, _, v in steps] == [2.0, 1.0, 0.0]
    assert steps[0][1] == pytest.approx(3.0, abs=0.06)
    assert steps[1][1] == pytest.approx(6.0, abs=0.06)


def test_rejects_non_numeric_file():
    with pytest.raises(ValueError):
        build_from_profile("hello\nworld", write_materials=False)
