#!/bin/bash
# Double-click in Finder: 10/130 standard vs Al/Ge co-doped SBS-suppression runs.
cd "$(dirname "$0")/.." || exit 1
PY=".venv311/bin/python"
LOG="tools/sbs_suppression_console.log"
{
  echo "=== pytest (synthetic engine) ==="
  (cd backend && "../$PY" -m pytest -p no:cacheprovider -q 2>&1 | tail -3)
  echo "=== 10/130 SBS suppression runs ==="
  MPLBACKEND=Agg PYTHONUNBUFFERED=1 "$PY" tools/sbs_suppression_runs.py 2>&1
  echo "=== DONE ==="
} 2>&1 | tee "$LOG"
echo
echo "Finished. You can close this window."
