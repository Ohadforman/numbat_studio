# NumBAT Studio

NumBAT Studio is a local premium engineering GUI for NumBAT focused entirely on circular fiber geometries and concentric layers. The stack is split cleanly into a FastAPI backend and a React + TypeScript + Vite frontend, with file-based project persistence, script export, live run orchestration, and a visually rich scientific workstation UI.

## Architecture

- `frontend/`
  - React + TypeScript + Vite
  - Tailwind CSS + custom theme tokens
  - workstation shell with section-based navigation, inspector, animated landing page, geometry preview, results plots, and code viewer
- `backend/`
  - FastAPI API
  - Pydantic schemas for materials, geometry, projects, runs, results, and simulation config
  - service layer for materials, geometry validation, projects, script export, runs, and results
  - isolated `numbat_adapter/` package for all NumBAT-specific imports and uncertain workflow calls
- `projects/`
  - file-based saved projects and run outputs
- `custom_materials/`
  - user-defined local materials in JSON
- `presets/`
  - example project presets written in the same shape the backend persists
- `exports/`
  - generated external artifacts

## File Tree

```text
numbat_studio/
├── README.md
├── backend/
│   ├── requirements.txt
│   └── app/
│       ├── main.py
│       ├── config.py
│       ├── api/
│       │   ├── routes_environment, materials, geometry, projects, runs, results, exports
│       ├── schemas/
│       │   ├── materials.py
│       │   ├── geometry.py
│       │   ├── simulation.py
│       │   ├── project.py
│       │   └── run.py
│       ├── services/
│       │   ├── material_service.py
│       │   ├── geometry_service.py
│       │   ├── project_service.py
│       │   ├── run_service.py
│       │   ├── results_service.py
│       │   └── export_service.py
│       ├── numbat_adapter/
│       │   ├── adapter.py
│       │   └── workflow.py
│       ├── persistence/file_store.py
│       ├── utils/ids.py
│       └── data/seed_materials.json
├── frontend/
│   ├── package.json
│   ├── tsconfig.json
│   ├── vite.config.ts
│   ├── tailwind.config.ts
│   ├── postcss.config.js
│   ├── index.html
│   └── src/
│       ├── app/App.tsx
│       ├── pages/HomePage.tsx
│       ├── components/common/
│       ├── components/layout/AppShell.tsx
│       ├── features/materials/MaterialLibrary.tsx
│       ├── features/geometry/
│       ├── features/simulation/SimulationSetup.tsx
│       ├── features/runs/RunCenter.tsx
│       ├── features/results/ResultsViewer.tsx
│       ├── features/projects/ProjectManager.tsx
│       ├── hooks/useLocalTheme.ts
│       ├── services/api.ts
│       ├── types/api.ts
│       ├── utils/format.ts
│       └── styles/index.css
├── custom_materials/
│   └── erbium_doped_silica_example.json
├── exports/
├── presets/
│   └── standard_core_cladding_project.json
└── projects/
```

## Backend Setup

```bash
cd /Users/ohadformanair/PycharmProjects/numbat_studio/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

The backend serves on `http://127.0.0.1:8000` by default.

## Frontend Setup

```bash
cd /Users/ohadformanair/PycharmProjects/numbat_studio/frontend
npm install
npm run dev
```

The Vite dev server runs on `http://127.0.0.1:5173` and proxies `/api` to the backend.

## NumBAT Wrapper

The NumBAT integration is intentionally isolated in:

- [`backend/app/numbat_adapter/adapter.py`](/Users/ohadformanair/PycharmProjects/numbat_studio/backend/app/numbat_adapter/adapter.py)
- [`backend/app/numbat_adapter/workflow.py`](/Users/ohadformanair/PycharmProjects/numbat_studio/backend/app/numbat_adapter/workflow.py)

How it works:

1. `adapter.py` tries a small set of import paths and records whether NumBAT is available.
2. `workflow.py` receives validated circular geometry and simulation config from the service layer.
3. If a known NumBAT entry point exists, it calls that real workflow.
4. If not, it returns a deterministic synthetic fallback result so the GUI, persistence, plotting, and export flow stay operational.
5. The only place that should change for installation-specific NumBAT details is the adapter layer, not the UI or API contracts.

## Notes

- The app intentionally supports only circular / concentric fiber geometries.
- The backend persists project state, scripts, results, and logs into local folders under `projects/`.
- `custom_materials/` is safe to edit by hand because materials are plain JSON with schema validation on save.
- The generated Python script is human-readable and designed to be adjusted outside the GUI for the exact NumBAT API available in your environment.

## Running the tests

```bash
cd backend
source .venv/bin/activate          # the venv from "Backend Setup"
pip install -r requirements-dev.txt
pytest
```

The suite covers structure planning and mesh mapping, the Studio material files, the exported script,
the run lifecycle (success, NumBAT `sys.exit`, restart recovery, cancellation, spawned-process execution)
and Lab campaigns (sweep summaries, convergence verdicts, cancellation). Without NumBAT installed it runs
against the synthetic fallback.

## Execution model

- Every solve, single or Lab, runs in its **own spawned process** (`backend/app/services/solver_process.py`).
  This isolates NumBAT's global state, turns its `sys.exit(1)` into a normal "failed" run, captures output
  from the compiled solver into `run.log`, and makes **Cancel** possible (the process is terminated).
- Runs or campaigns still "queued"/"running" when the server stops are marked **interrupted** on the next start.

## Mesh and convergence

`radial_resolution` (R) drives the NumBAT/Gmsh mesh (`mesh_parameters` in `workflow.py`):
far-field element = 12/R of the domain width, and about R/10 elements across the thinnest radial feature
(the core diameter for a standard fibre). Doubling R halves every element size. The Lab's
**Check mesh convergence** button re-solves the design at R, 1.5R and 2R and reports whether the Brillouin
frequency (default tolerance 0.5 %) and peak gain (5 %) have stopped changing.

## Studio materials

NumBAT only loads materials from its own `material_data` folder, so the Studio keeps its extra materials in
`backend/app/data/numbat_materials/` and copies them there at startup:

- `SiO2F_1wt_NumBATStudio`: 1 wt% fluorine-doped silica (n = 1.4392 at 1550 nm; longitudinal and shear
  velocities reduced by 3.6 % and 3.1 %, based on Koyamada et al., JLT 22, 631 (2004)). Adjust it to your preform.
- `Polyimide_Kapton_NumBATStudio`: Kapton-type coating (ρ = 1420 kg/m³, E = 2.5 GPa, ν = 0.34, n = 1.70;
  photoelastic constants set to 0).

## Validation against real NumBAT (2026-11-29)

`tools/Run NumBAT checks.command` (double-click in Finder) runs the test suite and then `tools/real_runs.py`,
which pushes real solves through the Studio's own services. Reports are in `tools/real_runs_report*.json`.
Standard SMF-28-like fibre (4.1 um Ge-doped core, 62.5 um silica cladding), 1550 nm, fixed Q = 1000:

| Finding | Evidence |
| --- | --- |
| The old n_eff seed (n_max - 0.01 = 1.4398) sat below the cladding index, so **every earlier run solved cladding modes** (n_eff ~ 1.43988) and gains were ~1e-9 to 1e-4. | Rounds 1-2 |
| Seeding at the core/cladding midpoint gives the guided mode: **n_eff = 1.44668** (SMF-28 is about 1.4468). | Run B2 |
| With the full 125 um cladding, the acoustic spectrum is ~0.1 MHz dense: 60 modes span about 2 MHz and miss the guided L01 (gain about 6e-6, 13 min). | Run B2 |
| Truncating the solve at 20 um: **peak gain 0.81 1/(W m) at 11.050 GHz** in 100 s. Using 15 / 20 / 30 um gives 0.821 / 0.813 / 0.808 (within 1.6 %). | Runs D, E |
| On finer meshes a single acoustic window missed the L01 mode. The band scan fixes this: R = 120 / 180 / 240 gives 0.813 / 0.802 / 0.769 at 11.0498 GHz, so **the frequency is converged and the gain is within 4.1 % (inside the 5 % tolerance)**. | Run F (round 3) |

Notes: the gain step grew (1.4 % then 4.1 %), so run R = 300 before relying on gains better than about 5 %. The
11.05 GHz shift is about 2 % above measured SMF-28 (~10.85 GHz) because the bundled Ge-doped silica uses
pure-silica stiffness. Fixed Q = 1000 gives a narrower linewidth than real fibre (~30 MHz), which raises the peak gain.

## SBS suppression study: 10/130 fibre, Al/Ge co-doping (2026-11-30)

`tools/sbs_suppression_runs.py` + `tools/sbs_followup_runs.py` (Finder: `tools/Run SBS suppression.command`), plots via
`tools/make_sbs_plots.py` -> `tools/sbs_10_130_plots/`. Method: acoustic anti-guiding by Al2O3/GeO2 co-doping
(Li et al., Opt. Express 15, 8290 (2007): 6 dB measured; Corning US7558461: 2.7-6.3 dB predicted). All designs keep the
identical optical core (10 um, NA 0.08); dopant coefficients from Jen et al. (1986).

| Al share of index step | core V_L vs cladding | summed-spectrum peak gain (25 um solve) | vs standard |
| --- | --- | --- | --- |
| 0 % (standard Ge) | -1.29 % | 0.304 1/(W m) @ 10.964 GHz | ref |
| 25 % | -0.71 % | 0.310 | +0.1 dB |
| 50 % | -0.13 % | 0.333 | +0.4 dB |
| 75 % | +0.45 % | 0.175 | -2.4 dB |
| 100 % | +1.02 % | 0.186 @ 11.221 GHz | -2.1 dB |

Solve radius 20/25/35 um: standard 0.314/0.304/0.301, Al-only 0.193/0.186/0.187 (summed peak converged; single-mode peak
is not, which is why the summed spectrum is the reported metric). 45 um solves were under-sampled (windows did not
reach the peak region) and are excluded. Model keeps silica photoelastic constants, density and Q = 1000 for every
glass, so it captures only the acoustic-guidance part of the Al effect.
