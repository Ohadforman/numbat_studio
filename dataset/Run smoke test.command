#!/bin/bash
# Double-click in Finder: 12 random designs through the dataset runner on this Mac.
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
PY=".venv311/bin/python"
{
  [ -f data/smoke/specs.jsonl ] || "$PY" dataset/sampler.py --seed 1 --count 12 --out data/smoke/specs.jsonl
  MPLBACKEND=Agg PYTHONUNBUFFERED=1 "$PY" dataset/runner.py --specs data/smoke/specs.jsonl --out data/smoke/run --workers 4 --timeout 1800
  echo "=== DONE ==="
} 2>&1 | tee -a data/smoke_console.log
echo; echo "Finished. You can close this window."
