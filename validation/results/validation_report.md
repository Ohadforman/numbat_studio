# Validation vs published measurements (2026-11-30 15:54, params nikles1997-mol-v3)

PASS 12  FAIL 16  ERROR 0

| status | check | role | measured | simulated | error | tolerance | source |
|---|---|---|---|---|---|---|---|
| PASS | bulk silica V_L (m/s) | held-out | 5970 | 5991.7 | +0.4% | 0% | Dragic & Ballato, Appl. Sci. 8, 1996 (2018), Table 3 |
| FAIL | bulk silica Brillouin FWHM at 11 GHz (MHz) | held-out | 17.0 | 21.05 | +23.8% | 20% | Dragic & Ballato, Appl. Sci. 8, 1996 (2018), Table 3 |
| FAIL | BFS 3 wt% GeO2, 9 um core, 1320 nm (GHz) | fit | 12.8138 | 12.945592 | +0.1318 | 0.005 | Nikles, Thevenaz, Robert, J. Lightwave Technol. 15, 1842 (1997) Sec. III |
| PASS | FWHM same fibre (MHz) | fit | 35.8 | 33.75 | -5.7% | 10% | Nikles, Thevenaz, Robert, J. Lightwave Technol. 15, 1842 (1997) Sec. III |
| PASS | BFS pure-silica core / F cladding, 1320 nm (GHz) | held-out | 13.0958 | 13.124368 | +0.02857 | 0.03 | Nikles, Thevenaz, Robert, J. Lightwave Technol. 15, 1842 (1997) Sec. V |
| FAIL | PSCF linewidth broader than Ge trend at 0 wt% (1 = yes) | held-out | 1.0 | 0.0 | -1 | 0 | Nikles, Thevenaz, Robert, J. Lightwave Technol. 15, 1842 (1997) Sec. V |
| PASS | BFS at 1550 vs scaled from 1320 (GHz) | physics | 11.0023 | 11.004799 | +0.002499 | 0.01 | BFS = 2 n_eff V / lambda |
| PASS | FWHM at 1550 vs nu^2 scaling (MHz) | physics | 24.39 | 24.25 | -0.6% | 10% | viscous loss: FWHM ~ nu_B^2 |
| FAIL | dBFS/dGeO2 at 1550 nm (MHz per mol%) | held-out | -107.0 | -87.1 | +18.6% | 15% | Shibata, Okamoto, Azuma, J. Opt. Soc. Am. B 6, 1167 (1989), abstract |
| PASS | acousto-optic overlap of step SMF (Aeff 83.7 um2) | held-out | 0.964 | 0.9424 | -2.2% | 3% | Ruffin, Li, Chen, Kobyakov, Annunziata, Opt. Lett. 30, 3123 (2005), Table 1 |
| PASS | g_B/Aeff of step SMF, random polarisation (1/(W m)) | held-out | 0.2055 | 0.1887 | -8.2% | 25% | Ruffin, Li, Chen, Kobyakov, Annunziata, Opt. Lett. 30, 3123 (2005), Table 1 |
| PASS | bulk dBFS/d[GeO2] at 1550 nm (MHz per mol%) | cross-check | -87.0 | -89.0 | -2.3% | 20% | Tsvetkov et al., Photonics 10, 1150 (2023) Table 1 |
| FAIL | bulk dBFS/d[Al2O3] at 1550 nm (MHz per mol%) | held-out | 50.0 | 91.0 | +82.0% | 20% | Tsvetkov et al., Photonics 10, 1150 (2023) Table 1 |
| FAIL | bulk dBFS/d[P2O5] at 1550 nm (MHz per mol%) | held-out | -99.0 | -75.5 | +23.7% | 20% | Tsvetkov et al., Photonics 10, 1150 (2023) Table 1 |
| FAIL | pure silica BFS at 1550 nm (GHz) | held-out | 11.08 | 11.1641 | +0.8% | 1% | Tsvetkov et al., Photonics 10, 1150 (2023) Sec. 2.3 |
| PASS | SMF-28 Aeff at 1550 nm (um2) | held-out | 78.3 | 80.1 | +2.3% | 5% | Deroh et al., heavily GeO2-doped fibres, 2019 (femto-st author manuscript), Table I |
| PASS | SMF-28 BFS at 1550 nm (GHz) | held-out | 10.845 | 10.83877 | -0.00623 | 0.03 | Deroh et al., heavily GeO2-doped fibres, 2019 (femto-st author manuscript), Table I |
| PASS | SMF-28 linewidth at 1550 nm (MHz) | held-out | 28.0 | 24.0 | -14.3% | 15% | Deroh et al., heavily GeO2-doped fibres, 2019 (femto-st author manuscript), Table I |
| FAIL | SMF-28 gB/Aeff at 1550 nm (1/(W m)) | held-out | 0.23 | 0.3147687905033177 | +36.9% | 30% | Deroh et al., heavily GeO2-doped fibres, 2019 (femto-st author manuscript), Table I |
| FAIL | SMF-28 BFS at 2000 nm (GHz) | held-out | 8.4 | 8.365926 | -0.03407 | 0.03 | Deroh et al., SBS at 2 um in IR glass fibres, OSA 2020 (femto-st author manuscript) |
| PASS | SMF-28 linewidth at 2000 nm (MHz) | held-out | 15.0 | 15.5 | +3.3% | 15% | Deroh et al., SBS at 2 um in IR glass fibres, OSA 2020 (femto-st author manuscript) |
| FAIL | SMF-28 gB/Aeff at 2000 nm (1/(W m)) | held-out | 0.25 | 0.15603754013114302 | -37.6% | 30% | Deroh et al., SBS at 2 um in IR glass fibres, OSA 2020 (femto-st author manuscript) |
| FAIL | HNLF 21 mol% GeO2, 5 um core: BFS (GHz) | stretch | 9.648 | 9.468652 | -0.1793 | 0.1 | Deroh et al., heavily GeO2-doped fibres, 2019 (femto-st author manuscript), Table I |
| FAIL | HNLF 21 mol% GeO2: linewidth (MHz) | stretch | 55.0 | 10.25 | -81.4% | 25% | Deroh et al., heavily GeO2-doped fibres, 2019 (femto-st author manuscript), Table I |
| FAIL | hi1060 (delta 0.48%, 5.3 um core) BFS at 1064 nm (GHz) | held-out | 15.76 | 15.655753 | -0.1042 | 0.08 | Song, Jung, Oh, Sensors 19, 4731 (2019) |
| FAIL | hi1060flex (delta 1.00%, 3.4 um core) BFS at 1064 nm (GHz) | held-out | 15.17 | 14.91443 | -0.2556 | 0.08 | Song, Jung, Oh, Sensors 19, 4731 (2019) |
| FAIL | 2.2 mol% P2O5 LMA fibre linewidth (MHz) | held-out | 34.0 | 26.25 | -22.8% | 20% | Tsvetkov et al., Photonics 10, 1150 (2023) Table 3 |
| FAIL | 2.2 mol% P2O5 LMA fibre gB (pm/W) = gain x Aeff(325 um2) | held-out | 13.4 | 23.42 | +74.8% | 30% | Tsvetkov et al., Photonics 10, 1150 (2023) Table 3 |

Notes:
- bulk_silica_fwhm: viscosity was fitted to fibre linewidths, which include waveguide broadening
- nikles_pscf_bfs: measured value = Ge-series extrapolation to 0 wt% (paper: excellent agreement)
- nikles_pscf_broader: simulated FWHM 29.25 MHz vs Ge trend 31.6 MHz (acoustic anti-guiding)
- shibata_ge_slope: Nikles fit was per wt%; this tests the wt%->mol% transfer and inter-paper consistency
- ruffin_overlap: design: 4.1 um core, 5.78 wt% GeO2 (chosen to give Aeff 83.7 um2; scalar model)
- ruffin_gain: from gB/(alpha Aeff) = 4461.95 /W with ASSUMED alpha = 0.2 dB/km; simulated co-polarised gain x 2/3
- tsvetkov_kf_GeO2: literature compilation (Jen, Dragic, Koyamada, Law, Deroh); GeO2 here is fitted to Nikles, so it is a consistency check
- tsvetkov_kf_Al2O3: literature compilation (Jen, Dragic, Koyamada, Law, Deroh); GeO2 here is fitted to Nikles, so it is a consistency check
- tsvetkov_kf_P2O5: literature compilation (Jen, Dragic, Koyamada, Law, Deroh); GeO2 here is fitted to Nikles, so it is a consistency check
- deroh_smf28_aeff: scalar LP01 model
- deroh_smf28_gain_1550: simulated = co-polarised peak gain; paper's polarisation convention not stated
- deroh_smf28_gain_2000: simulated = co-polarised peak gain; paper's polarisation convention not stated
- deroh_hnlf21_bfs: 21 mol% = 32 wt% is beyond the dataset limit (20 wt%) and the linear dopant model
- song_hi1060_bfs: GeO2 content inferred from the specified index difference (core composition proprietary)
- song_hi1060flex_bfs: GeO2 content inferred from the specified index difference (core composition proprietary)
- tsvetkov_control_fwhm: P2O5 viscosity from the Dragic & Ballato bulk end-member, not fitted
