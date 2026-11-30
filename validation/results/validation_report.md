# Validation vs published measurements (2026-11-30 14:55, params nikles1997-fit-v2)

PASS 6  FAIL 5  ERROR 0

| status | check | role | measured | simulated | error | tolerance | source |
|---|---|---|---|---|---|---|---|
| PASS | bulk silica V_L (m/s) | held-out | 5970 | 5974.8 | +0.1% | 0% | Dragic & Ballato, Appl. Sci. 8, 1996 (2018), Table 3 |
| PASS | bulk silica Brillouin FWHM at 11 GHz (MHz) | held-out | 17.0 | 19.42 | +14.2% | 20% | Dragic & Ballato, Appl. Sci. 8, 1996 (2018), Table 3 |
| PASS | BFS 3 wt% GeO2, 9 um core, 1320 nm (GHz) | fit | 12.8138 | 12.812824 | -0.000976 | 0.005 | Nikles, Thevenaz, Robert, J. Lightwave Technol. 15, 1842 (1997) Sec. III |
| PASS | FWHM same fibre (MHz) | fit | 35.8 | 35.75 | -0.1% | 10% | Nikles, Thevenaz, Robert, J. Lightwave Technol. 15, 1842 (1997) Sec. III |
| PASS | BFS pure-silica core / F cladding, 1320 nm (GHz) | held-out | 13.0958 | 13.087407 | -0.008393 | 0.03 | Nikles, Thevenaz, Robert, J. Lightwave Technol. 15, 1842 (1997) Sec. V |
| FAIL | PSCF linewidth broader than Ge trend at 0 wt% (1 = yes) | held-out | 1.0 | 0.0 | -1 | 0 | Nikles, Thevenaz, Robert, J. Lightwave Technol. 15, 1842 (1997) Sec. V |
| PASS | BFS at 1550 vs scaled from 1320 (GHz) | physics | 10.8895 | 10.891883 | +0.002383 | 0.01 | BFS = 2 n_eff V / lambda |
| FAIL | FWHM at 1550 vs nu^2 scaling (MHz) | physics | 25.83 | 17.25 | -33.2% | 10% | viscous loss: FWHM ~ nu_B^2 |
| FAIL | dBFS/dGeO2 at 1550 nm (MHz per mol%) | held-out | -107.0 | -132.1 | -23.5% | 15% | Shibata, Okamoto, Azuma, J. Opt. Soc. Am. B 6, 1167 (1989), abstract |
| FAIL | acousto-optic overlap of step SMF (Aeff 83.7 um2) | held-out | 0.964 | 0.9337 | -3.1% | 3% | Ruffin, Li, Chen, Kobyakov, Annunziata, Opt. Lett. 30, 3123 (2005), Table 1 |
| FAIL | g_B/Aeff of step SMF, random polarisation (1/(W m)) | held-out | 0.2055 | 0.3287 | +60.0% | 25% | Ruffin, Li, Chen, Kobyakov, Annunziata, Opt. Lett. 30, 3123 (2005), Table 1 |

Notes:
- bulk_silica_fwhm: viscosity was fitted to fibre linewidths, which include waveguide broadening
- nikles_pscf_bfs: measured value = Ge-series extrapolation to 0 wt% (paper: excellent agreement)
- nikles_pscf_broader: simulated FWHM 26.75 MHz vs Ge trend 31.6 MHz (acoustic anti-guiding)
- shibata_ge_slope: Nikles fit was per wt%; this tests the wt%->mol% transfer and inter-paper consistency
- ruffin_overlap: design: 4.1 um core, 5.78 wt% GeO2 (chosen to give Aeff 83.7 um2; scalar model)
- ruffin_gain: from gB/(alpha Aeff) = 4461.95 /W with ASSUMED alpha = 0.2 dB/km; simulated co-polarised gain x 2/3
