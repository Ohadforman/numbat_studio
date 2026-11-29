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
