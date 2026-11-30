#!/bin/bash
# Double-click in Finder: real NumBAT runs on the measured E003_1 profile.
cd "$(dirname "$0")/.." || exit 1
PY=".venv311/bin/python"
LOG="tools/profile_runs_console.log"
{
  echo "=== pytest (synthetic engine) ==="
  (cd backend && "../$PY" -m pytest -p no:cacheprovider -q)
  echo "=== measured-profile NumBAT runs ==="
  SKIP_SMF=1 MPLBACKEND=Agg PYTHONUNBUFFERED=1 "$PY" tools/profile_runs.py 2>&1
  echo "=== DONE ==="
} 2>&1 | tee "$LOG"
echo
echo "Finished. You can close this window."
