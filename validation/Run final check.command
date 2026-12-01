#!/bin/bash
# Double-click in Finder: unit tests, full validation vs papers, new station reference
# values, and a 12-design dataset smoke run with the validated dopant set. ~45 min.
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
export MPLBACKEND=Agg PYTHONUNBUFFERED=1
PY=.venv311/bin/python
{
  echo "== unit tests =="; (cd backend && ../$PY -m pytest -q tests/test_dehybridize.py 2>&1 | tail -3)
  echo "== validation =="; $PY validation/run_validation.py 2
  echo "== station reference values =="; $PY station/make_reference.py
  echo "== dataset smoke (validated set) =="
  rm -rf data/smoke_v3; $PY dataset/sampler.py --seed 3 --count 12 --out data/smoke_v3/specs.jsonl
  $PY dataset/runner.py --specs data/smoke_v3/specs.jsonl --out data/smoke_v3/run --workers 2 --timeout 1800
  echo "=== FINAL CHECK DONE ==="
} 2>&1 | tee validation/final_check_console.log
echo; echo "Finished. You can close this window."
