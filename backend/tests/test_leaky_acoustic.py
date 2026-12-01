"""Leaky acoustic mode solver: agrees with the finite-difference solver on guided cores,
radiates (complex frequency) on anti-guided cores, and the leakage falls as the contrast grows."""
from app.physics.glass import Glass, load_params
from app.physics.leaky_acoustic import leaky_mode
from app.physics.scalar_modes import estimate

P = load_params()


def _pair(core, clad, a, wl):
    g, c = Glass(core).properties(wl, P), Glass(clad).properties(wl, P)
    e = estimate([a, a + 35], [g["n"], c["n"]], [g["v_l"], c["v_l"]], [g["rho"], c["rho"]], wl, points=2500)
    return e, leaky_mode([a], [g["v_l"], c["v_l"]], wl, e["n_eff"], guess_hz=e["bfs_hz"])


def test_guided_matches_finite_difference():
    for core, a, wl in (({"GeO2": 6.1}, 4.1, 1550), ({"GeO2": 5.1}, 4.5, 1320)):
        e, lm = _pair(core, {}, a, wl)
        assert lm["converged"] and lm["guided"]
        assert lm["leak_fwhm_hz"] == 0
        assert abs(lm["f_hz"] - e["bfs_hz"]) < 0.1e6


def test_anti_guided_core_leaks():
    _, lm = _pair({"Al2O3": 2.44}, {}, 5.0, 1550)
    assert lm["converged"] and not lm["guided"]
    assert 1e6 < lm["leak_fwhm_hz"] < 30e6


def test_leakage_falls_with_velocity_contrast():
    """Stronger anti-guiding = larger impedance step = stronger reflection back into the
    core, so the leaky resonance lives longer (as in anti-resonant waveguides)."""
    leaks = [_pair({}, {"F": f}, 4.5, 1320)[1]["leak_fwhm_hz"] for f in (0.25, 0.5, 1.0, 2.0)]
    assert all(a > b > 0 for a, b in zip(leaks, leaks[1:]))
