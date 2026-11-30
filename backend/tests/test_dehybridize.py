"""Recovery of the core acoustic mode from core/cladding hybrids (truncated-domain artefact)."""
import numpy as np

from app.numbat_adapter.workflow import _dehybridize, _summed_gain_spectrum


def _hybrid_modes(g_core=26e6, g_clad=8.7e6, cos2=0.52, nu=10.892e9, coupling=1.0):
    """Two mixtures of one core mode (linewidth g_core) and one cladding mode, plus pure cladding modes."""
    modes = []
    for frac, df in ((cos2, 0.0), (1 - cos2, -0.04e6)):
        lw = frac * g_core + (1 - frac) * g_clad
        modes.append((nu + df, frac * coupling / lw, lw))
    for k in range(6):  # uncoupled cladding modes
        modes.append((nu + (k + 1) * 0.7e6, 1e-6 * coupling / g_clad, g_clad))
    return modes


def test_recovers_core_linewidth_and_gain():
    modes = _hybrid_modes()
    data, info = _dehybridize(np.array(modes))
    assert info["applied"]
    assert abs(info["linewidth_core_mhz"] - 26.0) < 0.3
    spec = _summed_gain_spectrum(modes)
    assert abs(spec["fwhm_mhz"] - 26.0) < 1.0
    assert abs(spec["peak_gain"] - 1.0 / 26e6) / (1.0 / 26e6) < 0.03


def test_clean_mode_untouched():
    modes = [(12.8127e9, 0.2, 35.7e6)] + [(12.8127e9 + k * 1e6, 1e-7, 14e6) for k in range(1, 8)]
    spec_on = _summed_gain_spectrum(modes)
    spec_off = _summed_gain_spectrum(modes, dehybridize=False)
    assert spec_on["fwhm_mhz"] == spec_off["fwhm_mhz"]
    assert spec_on["peak_gain"] == spec_off["peak_gain"]


def test_leaky_band_keeps_leakage_broadening():
    """Anti-guided core: the leaky resonance is sampled by many box modes whose
    coupling follows a Lorentzian envelope (width = leakage rate). Each box mode
    is a mixture  G_i = f_i G_core + (1 - f_i) G_clad. The reconstructed line
    must be ~G_core + leakage, not collapse to G_core."""
    g_core, g_clad, leak = 25e6, 9e6, 10e6
    d = np.linspace(-60e6, 60e6, 121)
    env = (leak / 2) ** 2 / ((leak / 2) ** 2 + d**2)
    fr = env / env.sum()
    modes = [(11.2e9 + di, fi / (fi * g_core + (1 - fi) * g_clad), fi * g_core + (1 - fi) * g_clad) for di, fi in zip(d, fr)]
    modes += [(11.4e9 + k * 1e6, 1e-14, g_clad) for k in range(5)]
    spec = _summed_gain_spectrum(modes)
    assert 0.85 * (g_core + leak) / 1e6 < spec["fwhm_mhz"] < 1.15 * (g_core + leak) / 1e6
