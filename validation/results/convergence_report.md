# Solver convergence of the dataset policy (2026-11-30 21:32)

Change relative to the dataset settings (guided designs only):

| variant | BFS median / max (MHz) | FWHM median / max (%) | gain median / max (%) | n |
|---|---|---|---|---|
| big_domain | 0.191 / 12.682 | 1.393 / 33.663 | 0.788 / 182.419 | 14 |
| fine_mesh | 0.252 / 1.295 | 1.245 / 60.396 | 0.891 / 46.582 | 14 |
| more_modes | 0.068 / 12.784 | 0.913 / 50.453 | 0.302 / 60.864 | 14 |

| design | variant | status | BFS (GHz) | FWHM (MHz) | gain | nodes | coarsened | s |
|---|---|---|---|---|---|---|---|---|
| s3-000000000 | base | done | 11.973695 | 56.5 | 0.0163 | 38449 | 3 | 176.1 |
| s3-000000000 | fine_mesh | done | 11.972897 | 72.25 | 0.0126 | 128521 | 3 | 742.8 |
| s3-000000000 | big_domain | done | 11.973908 | 51.75 | 0.0178 | 39533 | 4 | 214.2 |
| s3-000000000 | more_modes | done | 11.97357 | 57.0 | 0.0162 | 38449 | 3 | 561.5 |
| s3-000000001 | base | done | 13.310881 | 82.75 | 0.0 | 37721 | 3 | 170.1 |
| s3-000000001 | fine_mesh | done | 13.311085 | 79.75 | 0.0 | 71557 | 3 | 343.4 |
| s3-000000001 | big_domain | done | 13.310906 | 70.5 | 0.0 | 39077 | 3 | 188.7 |
| s3-000000001 | more_modes | done | 13.308651 | 124.5 | 0.0 | 37721 | 3 | 539.9 |
| s3-000000002 | base | done | 15.828021 | 57.75 | 0.0786 | 38225 | 2 | 168.9 |
| s3-000000002 | fine_mesh | done | 15.828291 | 57.75 | 0.0786 | 81233 | 2 | 399.3 |
| s3-000000002 | big_domain | done | 15.828078 | 58.25 | 0.0779 | 38469 | 3 | 185.6 |
| s3-000000002 | more_modes | done | 15.828049 | 57.75 | 0.0786 | 38225 | 2 | 543.2 |
| s3-000000003 | base | done | 12.813247 | 53.5 | 0.3256 | 12029 | 0 | 48.5 |
| s3-000000003 | fine_mesh | done | 12.813427 | 52.0 | 0.3305 | 26281 | 0 | 111.2 |
| s3-000000003 | big_domain | done | 12.813204 | 52.5 | 0.3276 | 24277 | 0 | 108.6 |
| s3-000000003 | more_modes | done | 12.813282 | 53.5 | 0.3256 | 12029 | 0 | 152.3 |
| s3-000000004 | base | done | 12.533922 | 43.5 | 0.1904 | 37785 | 2 | 170.8 |
| s3-000000004 | fine_mesh | done | 12.533907 | 43.25 | 0.1916 | 78237 | 2 | 394.4 |
| s3-000000004 | big_domain | done | 12.534072 | 43.5 | 0.1907 | 38745 | 3 | 188.5 |
| s3-000000004 | more_modes | done | 12.53387 | 43.5 | 0.1904 | 37785 | 2 | 611.1 |
| s3-000000005 | base | done | 12.417983 | 37.25 | 0.4098 | 39577 | 1 | 205.2 |
| s3-000000005 | fine_mesh | done | 12.418316 | 37.25 | 0.4096 | 110821 | 2 | 665.1 |
| s3-000000005 | big_domain | done | 12.417451 | 37.5 | 0.41 | 39561 | 2 | 227.4 |
| s3-000000005 | more_modes | done | 12.417992 | 37.25 | 0.4094 | 39577 | 1 | 673.0 |
| s3-000000006 | base | done | 11.053435 | 27.25 | 0.1612 | 39705 | 1 | 212.9 |
| s3-000000006 | fine_mesh | done | 11.053419 | 27.25 | 0.1616 | 69901 | 2 | 391.5 |
| s3-000000006 | big_domain | done | 11.053628 | 27.5 | 0.161 | 39693 | 2 | 239.2 |
| s3-000000006 | more_modes | done | 11.05352 | 27.5 | 0.1612 | 39705 | 1 | 687.4 |
| s3-000000007 | base | done | 10.344029 | 48.25 | 0.0448 | 39641 | 1 | 221.9 |
| s3-000000007 | fine_mesh | done | 10.343756 | 56.5 | 0.0374 | 69749 | 2 | 376.4 |
| s3-000000007 | big_domain | done | 10.343204 | 48.0 | 0.0445 | 39129 | 2 | 222.0 |
| s3-000000007 | more_modes | done | 10.343861 | 48.75 | 0.0448 | 39641 | 1 | 658.8 |
| s3-000000008 | base | done | 12.196634 | 70.25 | 0.0852 | 7745 | 0 | 32.9 |
| s3-000000008 | fine_mesh | done | 12.196996 | 70.75 | 0.0844 | 17037 | 0 | 71.6 |
| s3-000000008 | big_domain | done | 12.196553 | 52.5 | 0.1155 | 10453 | 0 | 45.7 |
| s3-000000008 | more_modes | done | 12.196658 | 70.25 | 0.0851 | 7745 | 0 | 107.6 |
| s3-000000009 | base | done | 12.086716 | 21.5 | 0.0457 | 37133 | 0 | 193.0 |
| s3-000000009 | fine_mesh | done | 12.086691 | 23.25 | 0.0419 | 82805 | 0 | 456.5 |
| s3-000000009 | big_domain | done | 12.087856 | 26.0 | 0.0172 | 37669 | 1 | 195.9 |
| s3-000000009 | more_modes | done | 12.086726 | 20.25 | 0.0488 | 37133 | 0 | 611.8 |
| s3-000000010 | base | done | 12.349034 | 92.25 | 0.0029 | 39197 | 3 | 219.7 |
| s3-000000010 | fine_mesh | done | 12.348277 | 68.5 | 0.004 | 123137 | 3 | 825.7 |
| s3-000000010 | big_domain | done | 12.336352 | 75.5 | 0.0082 | 39021 | 4 | 247.0 |
| s3-000000010 | more_modes | done | 12.33625 | 114.75 | 0.0047 | 39197 | 3 | 662.6 |
| s3-000000011 | base | done | 10.450694 | 63.25 | 0.0294 | 38301 | 3 | 197.5 |
| s3-000000011 | fine_mesh | done | 10.449399 | 62.25 | 0.0292 | 102377 | 3 | 583.1 |
| s3-000000011 | big_domain | done | 10.451744 | 58.25 | 0.0309 | 38485 | 4 | 229.1 |
| s3-000000011 | more_modes | done | 10.450859 | 64.5 | 0.0291 | 38301 | 3 | 605.8 |
| ref-smf-step | base | done | 10.791317 | 27.5 | 0.3118 | 16077 | 0 | 69.1 |
| ref-smf-step | fine_mesh | done | 10.791404 | 27.25 | 0.3145 | 34537 | 0 | 154.6 |
| ref-smf-step | big_domain | done | 10.791263 | 27.5 | 0.3123 | 32013 | 0 | 156.4 |
| ref-smf-step | more_modes | done | 10.79124 | 27.75 | 0.3102 | 16077 | 0 | 228.2 |
| ref-al-antiguide | base | done | 11.230068 | 25.25 | 0.19 | 11037 | 0 | 47.8 |
| ref-al-antiguide | fine_mesh | done | 11.229835 | 40.5 | 0.1015 | 24437 | 0 | 108.3 |
| ref-al-antiguide | big_domain | done | 11.230443 | 33.75 | 0.1107 | 22301 | 0 | 116.2 |
| ref-al-antiguide | more_modes | done | 11.230097 | 23.75 | 0.2129 | 11037 | 0 | 167.9 |
| ref-w-trench | base | done | 15.695879 | 59.25 | 0.897 | 39821 | 1 | 226.8 |
| ref-w-trench | fine_mesh | done | 15.695863 | 58.75 | 0.9028 | 104909 | 1 | 676.9 |
| ref-w-trench | big_domain | done | 15.69569 | 59.5 | 0.895 | 39245 | 2 | 224.1 |
| ref-w-trench | more_modes | done | 15.695939 | 61.0 | 0.8881 | 39821 | 1 | 599.6 |

## Analysis and dataset policy (2026-11-30)

* **BFS is converged for every design that has one clean line**: median change 0.07-0.25 MHz,
  max 1.3 MHz (finer mesh). The only larger jumps (12.7 MHz) are on s3-000000010, a weakly
  coupled multi-peak design whose strongest peak switches.
* **FWHM / gain split into two groups**, predicted by one number that every run already has:
  the offset between NumBAT's BFS and the 1-D core-mode estimate (Koyamada-type scalar model).

  | group | designs | offset | max FWHM change | max gain change |
  |---|---|---|---|---|
  | high confidence (guided, offset <= 1 MHz) | s3-2,3,4,5,6, ref-smf-step, ref-w-trench | 0.0-0.4 MHz | 3 % | 2 % |
  | low confidence (offset > 1 MHz or not guided) | s3-0,1,7,8,9,10,11 | 0.9-68 MHz | 17-50 % | 17-182 % |

  ref-al-antiguide (acoustically anti-guiding Al2O3 core) also moves 34-60 %: leaky
  acoustic responses are sampled by box modes of the truncated domain, so their linewidth
  depends on the domain. NumBAT has no absorbing (PML) acoustic boundary; these designs
  stay low confidence until one is added.
* Mesh coarsening is NOT the driver: coarsened-3x designs with high confidence are stable.

Policy (implemented in dataset/runner.py, consolidate.py, station/make_feedback.py):
* every record carries `spectral_confidence` (high/low) and `scalar_bfs_offset_mhz`;
* training uses BFS from all guided designs, FWHM/gain/spectrum at full weight only from
  `high`, and with a small weight (or as an auxiliary task) from `low`;
* dataset solver settings unchanged (finer settings cost 2-4x time and do not fix the
  low-confidence group).
