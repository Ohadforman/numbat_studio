# Validation vs published measurements (2026-12-01 12:47, params nikles1997-mol-v3+tsvetkov2023-AlP+Peta)

PASS 50  FAIL 13  ERROR 0

By role: ambiguous: 0 pass / 2 fail; cross-check: 2 pass / 0 fail; fit: 3 pass / 0 fail; held-out: 12 pass / 4 fail; held-out*: 1 pass / 3 fail; physics: 2 pass / 0 fail; source: 2 pass / 0 fail; stretch: 0 pass / 4 fail; theory: 28 pass / 0 fail

Roles: fit = used for calibration; held-out = never used for fitting; held-out* = held-out with an assumed composition;
physics = internal consistency; theory = closed-form textbook result; cross-check = model value from a paper;
source = paper the coefficient was taken from;
stretch = outside the dataset range; ambiguous = the paper's quantity definition is unclear (listed, not counted).

| status | check | role | measured | simulated | error | tolerance | source |
|---|---|---|---|---|---|---|---|
| PASS | bulk silica V_L (m/s) | held-out | 5970 | 5991.7 | +0.4% | 0% | Dragic & Ballato, Appl. Sci. 8, 1996 (2018), Table 3 |
| FAIL | bulk silica Brillouin FWHM at 11 GHz (MHz) | held-out | 17.0 | 21.05 | +23.8% | 20% | Dragic & Ballato, Appl. Sci. 8, 1996 (2018), Table 3 |
| PASS | BFS 3 mol% GeO2, 9 um core, 1320 nm (GHz) | fit | 12.8138 | 12.814169 | +0.000369 | 0.005 | Nikles, Thevenaz, Robert, J. Lightwave Technol. 15, 1842 (1997) Sec. III |
| PASS | FWHM same fibre (MHz) | fit | 35.8 | 36.0 | +0.6% | 10% | Nikles, Thevenaz, Robert, J. Lightwave Technol. 15, 1842 (1997) Sec. III |
| PASS | nikles_std_1320: LP01 n_eff | theory | 1.448831 | 1.4488233 | -7.7e-06 | 0.00015 | Gloge, Appl. Opt. 10, 2252 (1971): exact LP01 of a weakly guiding step fibre |
| PASS | nikles_std_1320: core-mode linewidth (MHz) | theory | 35.81 | 36.0 | +0.5% | 15% | viscous phonon damping Gamma = eta11 q^2 / rho (Auld, Acoustic Fields and Waves; Kobyakov et al., Adv. Opt. Photon. 2, 1 (2010)) |
| PASS | nikles_std_1320: guided L01 BFS, two independent 1-D solvers (GHz) | theory | 12.814027 | 12.814028 | +1e-06 | 0.0001 | transfer-matrix + outgoing-wave root (leaky_acoustic.py) vs finite-difference eigen (scalar_modes.py) |
| PASS | nikles_std_1320: peak gain (1/(W m)) | theory | 0.3144 | 0.3163 | +0.6% | 12% | g_B = 2 pi n^7 p12^2 / (c lambda^2 rho V dnu) (Agrawal, Nonlinear Fiber Optics; Kobyakov 2010) x acousto-optic overlap / Aeff |
| PASS | BFS pure-silica core / F cladding, 1320 nm (GHz) | held-out | 13.0958 | 13.12436 | +0.02856 | 0.03 | Nikles, Thevenaz, Robert, J. Lightwave Technol. 15, 1842 (1997) Sec. V |
| PASS | PSCF linewidth broader than Ge trend at 0 wt% (1 = yes) | held-out | 1.0 | 1.0 | +0 | 0 | Nikles, Thevenaz, Robert, J. Lightwave Technol. 15, 1842 (1997) Sec. V |
| PASS | BFS at 1550 vs scaled from 1320 (GHz) | physics | 10.8894 | 10.891906 | +0.002506 | 0.01 | BFS = 2 n_eff V / lambda |
| PASS | FWHM at 1550 vs nu^2 scaling (MHz) | physics | 26.01 | 26.0 | -0.0% | 10% | viscous loss: FWHM ~ nu_B^2 |
| PASS | ge2mol_1550: LP01 n_eff | theory | 1.444811 | 1.4448049 | -6.1e-06 | 0.00015 | Gloge, Appl. Opt. 10, 2252 (1971): exact LP01 of a weakly guiding step fibre |
| PASS | ge2mol_1550: core-mode linewidth (MHz) | theory | 24.5 | 24.75 | +1.0% | 15% | viscous phonon damping Gamma = eta11 q^2 / rho (Auld, Acoustic Fields and Waves; Kobyakov et al., Adv. Opt. Photon. 2, 1 (2010)) |
| PASS | ge2mol_1550: guided L01 BFS, two independent 1-D solvers (GHz) | theory | 10.981482 | 10.981483 | +1e-06 | 0.0001 | transfer-matrix + outgoing-wave root (leaky_acoustic.py) vs finite-difference eigen (scalar_modes.py) |
| PASS | ge2mol_1550: peak gain (1/(W m)) | theory | 0.1648 | 0.1673 | +1.5% | 12% | g_B = 2 pi n^7 p12^2 / (c lambda^2 rho V dnu) (Agrawal, Nonlinear Fiber Optics; Kobyakov 2010) x acousto-optic overlap / Aeff |
| PASS | ge4mol_1550: LP01 n_eff | theory | 1.446779 | 1.4467672 | -1.18e-05 | 0.00015 | Gloge, Appl. Opt. 10, 2252 (1971): exact LP01 of a weakly guiding step fibre |
| PASS | ge4mol_1550: core-mode linewidth (MHz) | theory | 27.18 | 27.5 | +1.2% | 15% | viscous phonon damping Gamma = eta11 q^2 / rho (Auld, Acoustic Fields and Waves; Kobyakov et al., Adv. Opt. Photon. 2, 1 (2010)) |
| PASS | ge4mol_1550: guided L01 BFS, two independent 1-D solvers (GHz) | theory | 10.804123 | 10.804124 | +1e-06 | 0.0001 | transfer-matrix + outgoing-wave root (leaky_acoustic.py) vs finite-difference eigen (scalar_modes.py) |
| PASS | ge4mol_1550: peak gain (1/(W m)) | theory | 0.2877 | 0.2913 | +1.3% | 12% | g_B = 2 pi n^7 p12^2 / (c lambda^2 rho V dnu) (Agrawal, Nonlinear Fiber Optics; Kobyakov 2010) x acousto-optic overlap / Aeff |
| PASS | ge6mol_1550: LP01 n_eff | theory | 1.449004 | 1.4489872 | -1.68e-05 | 0.00015 | Gloge, Appl. Opt. 10, 2252 (1971): exact LP01 of a weakly guiding step fibre |
| PASS | ge6mol_1550: core-mode linewidth (MHz) | theory | 29.7 | 30.0 | +1.0% | 15% | viscous phonon damping Gamma = eta11 q^2 / rho (Auld, Acoustic Fields and Waves; Kobyakov et al., Adv. Opt. Photon. 2, 1 (2010)) |
| PASS | ge6mol_1550: guided L01 BFS, two independent 1-D solvers (GHz) | theory | 10.63332 | 10.633321 | +1e-06 | 0.0001 | transfer-matrix + outgoing-wave root (leaky_acoustic.py) vs finite-difference eigen (scalar_modes.py) |
| PASS | ge6mol_1550: peak gain (1/(W m)) | theory | 0.3327 | 0.3365 | +1.1% | 12% | g_B = 2 pi n^7 p12^2 / (c lambda^2 rho V dnu) (Agrawal, Nonlinear Fiber Optics; Kobyakov 2010) x acousto-optic overlap / Aeff |
| FAIL | dBFS/dGeO2 at 1550 nm (MHz per mol%) | held-out | -107.0 | -87.0 | +18.7% | 15% | Shibata, Okamoto, Azuma, J. Opt. Soc. Am. B 6, 1167 (1989), abstract |
| PASS | acousto-optic overlap of step SMF (Aeff 83.7 um2) | held-out | 0.964 | 0.9424 | -2.2% | 3% | Ruffin, Li, Chen, Kobyakov, Annunziata, Opt. Lett. 30, 3123 (2005), Table 1 |
| PASS | g_B/Aeff of step SMF, random polarisation (1/(W m)) | held-out | 0.2055 | 0.1818 | -11.5% | 25% | Ruffin, Li, Chen, Kobyakov, Annunziata, Opt. Lett. 30, 3123 (2005), Table 1 |
| PASS | bulk dBFS/d[GeO2] at 1550 nm (MHz per mol%) | cross-check | -87.0 | -89.0 | -2.3% | 20% | Tsvetkov et al., Photonics 10, 1150 (2023) Table 1 |
| PASS | bulk dBFS/d[Al2O3] at 1550 nm (MHz per mol%) | source | 50.0 | 50.4 | +0.8% | 20% | Tsvetkov et al., Photonics 10, 1150 (2023) Table 1 |
| PASS | bulk dBFS/d[P2O5] at 1550 nm (MHz per mol%) | source | -99.0 | -99.8 | -0.8% | 20% | Tsvetkov et al., Photonics 10, 1150 (2023) Table 1 |
| PASS | pure silica BFS at 1550 nm (GHz) | cross-check | 11.08 | 11.1641 | +0.8% | 1% | Tsvetkov et al., Photonics 10, 1150 (2023) Sec. 2.3 |
| PASS | SMF-28 Aeff at 1550 nm (um2) | held-out | 78.3 | 80.1 | +2.3% | 5% | Deroh et al., heavily GeO2-doped fibres, 2019 (femto-st author manuscript), Table I |
| PASS | smf28_1550: LP01 n_eff | theory | 1.446059 | 1.4460478 | -1.12e-05 | 0.00015 | Gloge, Appl. Opt. 10, 2252 (1971): exact LP01 of a weakly guiding step fibre |
| PASS | smf28_1550: core-mode linewidth (MHz) | theory | 26.64 | 26.75 | +0.4% | 15% | viscous phonon damping Gamma = eta11 q^2 / rho (Auld, Acoustic Fields and Waves; Kobyakov et al., Adv. Opt. Photon. 2, 1 (2010)) |
| PASS | smf28_1550: guided L01 BFS, two independent 1-D solvers (GHz) | theory | 10.838608 | 10.838609 | +1e-06 | 0.0001 | transfer-matrix + outgoing-wave root (leaky_acoustic.py) vs finite-difference eigen (scalar_modes.py) |
| PASS | smf28_1550: peak gain (1/(W m)) | theory | 0.2843 | 0.2857 | +0.5% | 12% | g_B = 2 pi n^7 p12^2 / (c lambda^2 rho V dnu) (Agrawal, Nonlinear Fiber Optics; Kobyakov 2010) x acousto-optic overlap / Aeff |
| PASS | SMF-28 BFS at 1550 nm (GHz) | held-out | 10.845 | 10.838643 | -0.006357 | 0.03 | Deroh et al., heavily GeO2-doped fibres, 2019 (femto-st author manuscript), Table I |
| PASS | SMF-28 linewidth at 1550 nm (MHz) | held-out | 28.0 | 26.75 | -4.5% | 15% | Deroh et al., heavily GeO2-doped fibres, 2019 (femto-st author manuscript), Table I |
| PASS | SMF-28 gB/Aeff at 1550 nm (1/(W m)), random polarisation | held-out | 0.23 | 0.1905 | -17.2% | 25% | Deroh et al., heavily GeO2-doped fibres, 2019 (femto-st author manuscript), Table I |
| PASS | smf28_2000: LP01 n_eff | theory | 1.439282 | 1.4392671 | -1.49e-05 | 0.00015 | Gloge, Appl. Opt. 10, 2252 (1971): exact LP01 of a weakly guiding step fibre |
| PASS | smf28_2000: core-mode linewidth (MHz) | theory | 15.85 | 16.25 | +2.5% | 15% | viscous phonon damping Gamma = eta11 q^2 / rho (Auld, Acoustic Fields and Waves; Kobyakov et al., Adv. Opt. Photon. 2, 1 (2010)) |
| PASS | smf28_2000: guided L01 BFS, two independent 1-D solvers (GHz) | theory | 8.365928 | 8.365929 | +1e-06 | 0.0001 | transfer-matrix + outgoing-wave root (leaky_acoustic.py) vs finite-difference eigen (scalar_modes.py) |
| PASS | smf28_2000: peak gain (1/(W m)) | theory | 0.148 | 0.1516 | +2.4% | 12% | g_B = 2 pi n^7 p12^2 / (c lambda^2 rho V dnu) (Agrawal, Nonlinear Fiber Optics; Kobyakov 2010) x acousto-optic overlap / Aeff |
| PASS | SMF-28 BFS at 2000 nm (GHz) | held-out | 8.4 | 8.366186 | -0.03381 | 0.06 | Deroh et al., SBS at 2 um in IR glass fibres, OSA 2020 (femto-st author manuscript) |
| PASS | SMF-28 linewidth at 2000 nm (MHz) | held-out | 15.0 | 16.25 | +8.3% | 15% | Deroh et al., SBS at 2 um in IR glass fibres, OSA 2020 (femto-st author manuscript) |
| FAIL | SMF-28 gB/Aeff at 2000 nm (1/(W m)), random polarisation | held-out | 0.25 | 0.1011 | -59.6% | 25% | Deroh et al., SBS at 2 um in IR glass fibres, OSA 2020 (femto-st author manuscript) |
| FAIL | HNLF 21 mol% GeO2, 5 um core: BFS (GHz) | stretch | 9.648 | 9.468369 | -0.1796 | 0.1 | Deroh et al., heavily GeO2-doped fibres, 2019 (femto-st author manuscript), Table I |
| FAIL | HNLF 21 mol% GeO2: linewidth (MHz) | stretch | 55.0 | 39.25 | -28.6% | 25% | Deroh et al., heavily GeO2-doped fibres, 2019 (femto-st author manuscript), Table I |
| FAIL | hi1060 (delta 0.48%, 5.3 um core) BFS at 1064 nm (GHz) | held-out* | 15.76 | 15.655516 | -0.1045 | 0.08 | Song, Jung, Oh, Sensors 19, 4731 (2019) |
| FAIL | hi1060flex (delta 1.00%, 3.4 um core) BFS at 1064 nm (GHz) | held-out* | 15.17 | 14.913623 | -0.2564 | 0.08 | Song, Jung, Oh, Sensors 19, 4731 (2019) |
| FAIL | SMF-28 Ultra L01 BFS at 1064 nm (GHz) | held-out | 15.79 | 15.828451 | +0.03845 | 0.03 | Kikuchi & Yamazaki, SMF-28 Ultra at 1064 nm, arXiv:2601.06569, Tables 3-4 |
| FAIL | SMF-28 Ultra L01 linewidth at 1064 nm (MHz) | ambiguous | 30.0 | 57.75 | +92.5% | 15% | Kikuchi & Yamazaki, SMF-28 Ultra at 1064 nm, arXiv:2601.06569, Tables 3-4 |
| FAIL | SMF-28 Ultra L01 gB/Aeff at 1064 nm (1/(W m)), random pol. | ambiguous | 0.16 | 0.3103 | +93.9% | 30% | Kikuchi & Yamazaki, SMF-28 Ultra at 1064 nm, arXiv:2601.06569, Tables 3-4 |
| PASS | smf28u_1064: LP01 n_eff | theory | 1.453092 | 1.4530843 | -7.7e-06 | 0.00015 | Gloge, Appl. Opt. 10, 2252 (1971): exact LP01 of a weakly guiding step fibre |
| PASS | smf28u_1064: core-mode linewidth (MHz) | theory | 57.66 | 57.75 | +0.2% | 15% | viscous phonon damping Gamma = eta11 q^2 / rho (Auld, Acoustic Fields and Waves; Kobyakov et al., Adv. Opt. Photon. 2, 1 (2010)) |
| PASS | smf28u_1064: guided L01 BFS, two independent 1-D solvers (GHz) | theory | 15.8283 | 15.828301 | +1e-06 | 0.0001 | transfer-matrix + outgoing-wave root (leaky_acoustic.py) vs finite-difference eigen (scalar_modes.py) |
| PASS | smf28u_1064: peak gain (1/(W m)) | theory | 0.4632 | 0.4655 | +0.5% | 12% | g_B = 2 pi n^7 p12^2 / (c lambda^2 rho V dnu) (Agrawal, Nonlinear Fiber Optics; Kobyakov 2010) x acousto-optic overlap / Aeff |
| PASS | OFS AllWave BFS at 1550 nm (GHz) | held-out* | 10.8413 | 10.838643 | -0.002657 | 0.04 | Alasia et al., SPIE 5855 (2005), Table 3 (OFS AllWave, G.652.D, 295 K) |
| FAIL | ultra-low-loss pure-silica-core fibre BFS at 1550 nm (GHz) | held-out* | 11.03 | 11.15649 | +0.1265 | 0.06 | Kapa, Schreier, Krebber, Sensors 19, 1527 (2019), Sec. 2 (ultra-low-loss fibre) |
| PASS | 2.2 mol% P2O5 LMA fibre linewidth (MHz) | fit | 34.0 | 34.0 | +0.0% | 20% | Tsvetkov et al., Photonics 10, 1150 (2023) Table 3 |
| PASS | 2.2 mol% P2O5 LMA fibre gB (pm/W) = gain x Aeff(325 um2), random pol. | held-out | 13.4 | 13.9 | +3.7% | 30% | Tsvetkov et al., Photonics 10, 1150 (2023) Table 3 |
| FAIL | acoustic velocity of 26.0 mol% Al2O3 fibre A from BFS and mode index (m/s) | stretch | 6721.7 | 6392.3 | -4.9% | 3% | Dragic/Ballato sapphire-derived fibres, US 9,139,467 B2 Tables 1-2 |
| FAIL | acoustic velocity of 29.5 mol% Al2O3 fibre B from BFS and mode index (m/s) | stretch | 6880.2 | 6437.1 | -6.4% | 3% | Dragic/Ballato sapphire-derived fibres, US 9,139,467 B2 Tables 1-2 |

Notes:
- bulk_silica_fwhm: viscosity is fitted to Nikles' fibres, whose own 0 % extrapolation (31.6 MHz @13.1 GHz) scales to ~22 MHz at 11 GHz: tension between papers
- theory_neff_nikles_std_1320: NumBAT is full-vector; the scalar solution differs by O(delta^2)
- theory_fwhm_nikles_std_1320: closed form assumes all acoustic energy in the core glass; waveguide spreading lowers it slightly
- theory_leaky_vs_fd_nikles_std_1320: guided core: leakage must be 0
- theory_gain_nikles_std_1320: g_B = 2.483e-11 m/W, overlap 0.974, Aeff 77.0 um2 (scalar)
- nikles_pscf_bfs: measured value = Ge-series extrapolation to 0 wt% (paper: excellent agreement)
- nikles_pscf_broader: material + leakage = 32.2 MHz (leak 2.29 MHz) vs Ge trend 31.6 MHz; raw FEM 29.5 MHz
- theory_neff_ge2mol_1550: NumBAT is full-vector; the scalar solution differs by O(delta^2)
- theory_fwhm_ge2mol_1550: closed form assumes all acoustic energy in the core glass; waveguide spreading lowers it slightly
- theory_leaky_vs_fd_ge2mol_1550: guided core: leakage must be 0
- theory_gain_ge2mol_1550: g_B = 2.573e-11 m/W, overlap 0.893, Aeff 139.4 um2 (scalar)
- theory_neff_ge4mol_1550: NumBAT is full-vector; the scalar solution differs by O(delta^2)
- theory_fwhm_ge4mol_1550: closed form assumes all acoustic energy in the core glass; waveguide spreading lowers it slightly
- theory_leaky_vs_fd_ge4mol_1550: guided core: leakage must be 0
- theory_gain_ge4mol_1550: g_B = 2.339e-11 m/W, overlap 0.972, Aeff 79.0 um2 (scalar)
- theory_neff_ge6mol_1550: NumBAT is full-vector; the scalar solution differs by O(delta^2)
- theory_fwhm_ge6mol_1550: closed form assumes all acoustic energy in the core glass; waveguide spreading lowers it slightly
- theory_leaky_vs_fd_ge6mol_1550: guided core: leakage must be 0
- theory_gain_ge6mol_1550: g_B = 2.167e-11 m/W, overlap 0.988, Aeff 64.4 um2 (scalar)
- shibata_ge_slope: papers disagree: Nikles -94/mol% @1320 (= -80 @1550), Tsvetkov -87, Shibata -107
- ruffin_overlap: design: 4.1 um core, 5.78 wt% GeO2 (chosen to give Aeff 83.7 um2; scalar model)
- ruffin_gain: from gB/(alpha Aeff) = 4461.95 /W with ASSUMED alpha = 0.2 dB/km; simulated co-polarised gain x 2/3
- tsvetkov_kf_GeO2: Al2O3/P2O5 coefficients are TAKEN from this table (role 'source'); GeO2 is fitted to Nikles, so it is an independent cross-check
- tsvetkov_kf_Al2O3: Al2O3/P2O5 coefficients are TAKEN from this table (role 'source'); GeO2 is fitted to Nikles, so it is an independent cross-check
- tsvetkov_kf_P2O5: Al2O3/P2O5 coefficients are TAKEN from this table (role 'source'); GeO2 is fitted to Nikles, so it is an independent cross-check
- tsvetkov_silica_bfs: model value quoted by the paper (V = 5944 m/s), not a measurement
- deroh_smf28_aeff: scalar LP01 model
- theory_neff_smf28_1550: NumBAT is full-vector; the scalar solution differs by O(delta^2)
- theory_fwhm_smf28_1550: closed form assumes all acoustic energy in the core glass; waveguide spreading lowers it slightly
- theory_leaky_vs_fd_smf28_1550: guided core: leakage must be 0
- theory_gain_smf28_1550: g_B = 2.400e-11 m/W, overlap 0.948, Aeff 80.1 um2 (scalar)
- deroh_smf28_gain_1550: measured value = 21/(P_th L) (threshold rule); simulated co-polarised gain x 2/3 (random polarisation)
- theory_neff_smf28_2000: NumBAT is full-vector; the scalar solution differs by O(delta^2)
- theory_fwhm_smf28_2000: closed form assumes all acoustic energy in the core glass; waveguide spreading lowers it slightly
- theory_leaky_vs_fd_smf28_2000: guided core: leakage must be 0
- theory_gain_smf28_2000: g_B = 2.305e-11 m/W, overlap 0.867, Aeff 135.0 um2 (scalar)
- deroh_smf28_bfs_2000: paper gives the wavelength only as ~2 um; 1 % in wavelength = 84 MHz
- deroh_smf28_gain_2000: measured value = 21/(P_th L) (threshold rule); simulated co-polarised gain x 2/3 (random polarisation); NOTE the paper's ~2 um wavelength is approximate and its gain rises vs 1550 nm although Aeff grows
- deroh_hnlf21_bfs: 21 mol% = 32 wt% is beyond the dataset limit (20 wt%) and the linear dopant model
- song_hi1060_bfs: * composition proprietary: GeO2-only core inferred from the specified index difference; a co-doped/F-trench design shifts the BFS
- song_hi1060flex_bfs: * composition proprietary: GeO2-only core inferred from the specified index difference; a co-doped/F-trench design shifts the BFS
- kikuchi_smf28u_bfs: GeO2 6.45 wt% from the paper's core/cladding index (delta 0.360 %), a = 4.2 um
- kikuchi_smf28u_fwhm: paper reports Gamma/2pi from a model fit; FWHM = Gamma/2pi or 2 Gamma/2pi depending on convention (2x -> 60 MHz); not counted
- kikuchi_smf28u_gain: fitted 160 /(W km) vs the paper's own theory 258; normalised-mode G_B definition, no Aeff; not counted
- theory_neff_smf28u_1064: NumBAT is full-vector; the scalar solution differs by O(delta^2)
- theory_fwhm_smf28u_1064: closed form assumes all acoustic energy in the core glass; waveguide spreading lowers it slightly
- theory_leaky_vs_fd_smf28u_1064: guided core: leakage must be 0
- theory_gain_smf28u_1064: g_B = 2.427e-11 m/W, overlap 0.992, Aeff 52.0 um2 (scalar)
- alasia_allwave_bfs: * design assumed = SMF-28 class (3.6 mol% GeO2, 8.2 um core)
- kapa_ull_bfs: * design assumed (G.654: pure silica core, F cladding -0.30 %, a = 5.5 um); temperature and core chlorine unknown
- tsvetkov_control_fwhm: k_eta(P2O5) is fitted to this fibre (end-member mixing alone gave 26 MHz)
- tsvetkov_control_gb: simulated co-polarised gain x 2/3
- clemson_A_velocity: far beyond the dataset limit; tests how far the linear Al2O3 coefficient extrapolates
- clemson_B_velocity: far beyond the dataset limit; tests how far the linear Al2O3 coefficient extrapolates
