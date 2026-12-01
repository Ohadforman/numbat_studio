#!/bin/bash
# Double-click in Finder: (1) radius-ensemble study on the low-confidence designs,
# (2) realistic-fibre smoke run (2 designs per manufacturable class, ensemble on). ~2-3 h.
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
export MPLBACKEND=Agg PYTHONUNBUFFERED=1
PY=.venv311/bin/python
{
  echo "== ensemble study =="; rm -rf data/ensemble_work; $PY validation/ensemble_study.py 2
  echo "== realistic smoke =="; rm -rf data/realistic_smoke; $PY validation/make_realistic_smoke.py
  $PY dataset/runner.py --specs data/realistic_smoke/specs.jsonl --out data/realistic_smoke/run --workers 2 --timeout 3600
  echo "=== ACCURACY STUDY DONE ==="
} 2>&1 | tee validation/accuracy_console.log
echo; echo "Finished. You can close this window."
