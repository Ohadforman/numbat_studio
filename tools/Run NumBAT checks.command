#!/bin/bash
# Double-click in Finder: runs the (fast) test suite, then real NumBAT validation runs.
cd "$(dirname "$0")/.." || exit 1
PY=".venv311/bin/python"
LOG="tools/real_runs_console.log"
{
  echo "=== pytest (synthetic engine) ==="
  "$PY" -m pip install -q --disable-pip-version-check pytest httpx 2>&1 | tail -2
  (cd backend && "../$PY" -m pytest -p no:cacheprovider -rs)
  echo "=== real NumBAT runs ==="
  MPLBACKEND=Agg PYTHONUNBUFFERED=1 "$PY" tools/real_runs.py 2>&1
  echo "=== DONE ==="
} 2>&1 | tee "$LOG"
echo
echo "Finished. You can close this window."
