#!/bin/bash
# Double-click in Finder: radius-ensemble on acoustically anti-guided designs (Al2O3 core,
# pure-silica core with F cladding), then the full validation (papers + theory). ~1.5 h.
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
export MPLBACKEND=Agg PYTHONUNBUFFERED=1
PY=.venv311/bin/python
{
  echo "== anti-guided ensemble =="; rm -rf data/ensemble_work
  ENSEMBLE_TAG=_antiguided $PY validation/ensemble_study.py 2 ref-al-antiguide r21-000000001
  echo "== validation =="; $PY validation/run_validation.py 2
  echo "=== ANTIGUIDED + VALIDATION DONE ==="
} 2>&1 | tee validation/antiguided_validation_console.log
echo; echo "Finished. You can close this window."
