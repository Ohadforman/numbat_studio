# Radius-ensemble averaging of low-confidence designs

| design | confidence after | FWHM single -> ensemble (MHz) | gain single -> ensemble | split-half FWHM / gain / BFS | s |
|---|---|---|---|---|---|
| ref-al-antiguide | leaky_model | 25.25 -> 32.803 | 0.19 -> 0.1328 | 22.03 % / 29.4 % / 0.36 MHz | 241.3 |
| r21-000000021 | leaky_model | 29.25 -> 23.329 | 0.1607 -> 0.1992 | 27.78 % / 28.11 % / 0.125 MHz | 440.1 |
| r21-000000001 | leaky_model | 29.25 -> 25.051 | 0.1436 -> 0.1609 | 11.25 % / 13.26 % / 0.337 MHz | 683.6 |

Leaky-mode line model (anti-guided cores):

| design | material (MHz) | leakage (MHz) | FWHM (MHz) | gain | area spread | FEM ensemble FWHM |
|---|---|---|---|---|---|---|
| ref-al-antiguide | 26.479 | 6.324 | 32.803 | 0.1328 | 7.01 % | 29.5 |
| r21-000000021 | 21.637 | 1.692 | 23.329 | 0.1992 | 0.69 % | 31.5 |
| r21-000000001 | 21.635 | 3.417 | 25.051 | 0.1609 | 4.97 % | 20.0 |
