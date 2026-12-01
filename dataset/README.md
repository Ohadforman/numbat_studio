# SBS surrogate: dataset factory and plan

Goal: a neural network that predicts NumBAT's SBS results (Brillouin frequency, peak gain,
linewidth, n_eff and the gain spectrum) for any concentric fibre profile in milliseconds,
trained on simulations whose physics is calibrated against published measurements.

## Phases

1. **Calibrate the physics** (`calibration/`). The glass model (`backend/app/physics/glass.py`)
   maps a composition (wt% GeO2, F, Al2O3, P2O5, B2O3, TiO2) to n, rho, V_L, V_S, p12 and
   viscosity. Uncertain coefficients are fitted to measurements in `calibration/benchmarks.json`
   and saved to `calibration/glass_params.json`.
   - [x] Nikles 1997 Ge series: BFS and linewidth vs GeO2 at 1320 nm (`run_nikles_calibration.py`)
   - [ ] Absolute gain: Ruffin 2005 step-index (fit silica p12 / polarisation factor)
   - [ ] Al2O3: Li 2007 (+6 dB) and Dragic data (p12, viscosity, density of Al2O3)
   - [ ] F-doped / pure-silica-core fibres; P2O5
2. **Solver policy** (`dataset/runner.py: solver_settings`). Convergence tests per family
   (solve radius, mesh, acoustic windows) so every sample is trustworthy at minimum cost.
3. **Generate data** on the Windows PC (below). Start with ~2k samples to measure speed and
   failure rate, then scale.
4. **Train** a network on a radial-grid encoding of the material channels -> outputs; test on
   held-out simulations *and* on the benchmark measurements.

## Design space (`dataset/sampler.py`)

Every concentric profile NumBAT can mesh: 1-14 rings + cladding (NumBAT's 15-layer limit),
any dopant mix per ring. Families: step 30 %, W/trench/ring 20 %, multi-ring 20 %,
graded alpha-profile 15 %, smooth random (measured-like) 15 %. Wavelength 1000-1700 nm
(half at 1064 / 1310 / 1550). Designs are reproducible from (seed, index).

**Dopant sets** (`--dopant-set`): the default `validated` keeps every composition inside the
range the simulation was checked against published measurements
(`validation/results/validation_report.md`): GeO2 <= 20 wt%, F <= 2.5 wt%, P2O5 <= 6 wt%,
Al2O3 <= 6 wt%; no B2O3 / TiO2 (no fibre data). `all` adds B2O3, TiO2 and the wider
Al2O3/P2O5 ranges -- use it only after those dopants are validated. Every record stores
`glass_params_version` and the design's `dopant_set`.

## Output quality labels

Every record has `outputs.guided` (pump is core-guided) and `outputs.spectral_confidence`
(`high` when NumBAT's peak agrees with the 1-D core-mode estimate within 1 MHz). The
convergence study (`validation/results/convergence_report.md`) showed high-confidence FWHM
and gain are stable to <= 3 % under finer mesh / bigger domain / more modes, low-confidence
ones move 8-50 %. BFS is reliable for all guided designs. Train BFS on all guided designs and
FWHM/gain/spectrum on `high` (low weight for `low`).

## Accuracy policy (dataset/runner.py)

* **Refinement**: a design whose mesh NumBAT had to coarsen >= 2x is re-solved with radial
  resolution 180 and a 120k-node budget before anything else (`outputs.refined` keeps the coarse values).
* **Ensemble / leaky model**: low-confidence guided designs are re-solved at 4 truncation radii and
  averaged; acoustically anti-guided cores get the leaky-mode line model (`spectral_confidence`
  = high / medium / leaky_model / low).
* **Audit**: 5 % of designs (fixed by id) get one extra strict solve (fine mesh, 1.5x domain, 2x
  modes); `outputs.audit` holds the difference. `make_feedback.bat` reports it (D216 if the median
  error on high-confidence designs exceeds 3 % or 1 MHz).

Policy test (validation/policy_smoke_console.log, 12 designs, 50 % audit): high-confidence audit
BFS 0.09 / 0.17 MHz (median / max), FWHM 1.5 / 2.3 %, gain 1.3 / 2.3 %; refinement changed
high-confidence designs by <= 1.4 % but corrected a heavily coarsened low-confidence design by 54 %.

## Running on the Windows PC

1. Install **Docker Desktop** (WSL 2 backend) and the current **NVIDIA driver**. In
   `%UserProfile%\.wslconfig` give WSL most of the machine. For the work PC
   (Core Ultra 7 265K: 8 P + 12 E cores, 64 GB RAM, RTX 5070 12 GB):
   ```
   [wsl2]
   processors=20
   memory=52GB
   swap=16GB
   ```
   then `wsl --shutdown` and restart Docker Desktop.
2. Copy the `numbat_studio` folder (without `.venv*`, `projects/`, `frontend/node_modules`) to the PC,
   or `git clone` it.
3. Build (from the `numbat_studio` folder, PowerShell):
   ```
   docker build -f dataset/Dockerfile -t numbat-dataset .
   ```
   The build compiles NumBAT and runs the test suite.
4. Make design specs and run (data goes to `D:\sbs-data`, adjust as needed):
   ```
   docker run --rm -v D:\sbs-data:/data --entrypoint python numbat-dataset dataset/sampler.py --seed 1 --count 2000 --out /data/specs_s1_0.jsonl
   docker run --rm -v D:\sbs-data:/data numbat-dataset --specs /data/specs_s1_0.jsonl --out /data/run_s1_0 --workers 16
   ```
   Re-running the second command resumes (finished ids are skipped).
5. Merge for training:
   ```
   docker run --rm -v D:\sbs-data:/data --entrypoint python numbat-dataset dataset/consolidate.py /data/run_s1_0 --out /data/dataset.parquet
   ```

Rule of thumb: workers = physical cores - 2; ~2-4 GB RAM per worker for the finest meshes.

### What the GPU is for

NumBAT's solver (sparse LU + ARPACK eigen-solves) runs on the CPU; its optional NVIDIA build only
links cuBLAS and does not move the FEM solve to the GPU. So: **CPU cores generate the data, the GPU
trains the network** (`dataset/Dockerfile.train`, PyTorch + CUDA; run with `--gpus all`). Both can
run at the same time. Once a first model exists, the GPU also drives *active learning*: the network
scores millions of candidate designs and the CPU simulates only the ones it is least sure about.

## Record contents (`records.jsonl`, one line per design)

`spec` (the design), `layer_props` (n, rho, V_L, V_S, p12, eta per layer at the wavelength),
`solver` settings, `status`, and `outputs`: n_eff, guided flag, q_ac, BFS, summed-spectrum peak
gain and FWHM, strongest-mode gain, top 5 acoustic modes, the gain spectrum resampled to 256
points over BFS +/- 0.3 GHz, and QC flags (band coverage, mesh coarsening, warnings).
