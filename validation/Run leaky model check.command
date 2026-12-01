#!/bin/bash
# Double-click in Finder: unit tests, anti-guided designs with the leaky-mode line model,
# then the full validation (papers + theory). ~1.5 h.
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
export MPLBACKEND=Agg PYTHONUNBUFFERED=1
PY=.venv311/bin/python
{
  echo "== unit tests =="; (cd backend && ../$PY -m pytest -q tests/test_leaky_acoustic.py tests/test_dehybridize.py -p no:cacheprovider 2>&1 | tail -3)
  echo "== anti-guided with leaky model =="; rm -rf data/ensemble_work
  ENSEMBLE_TAG=_leaky $PY validation/ensemble_study.py 2 ref-al-antiguide r21-000000001 r21-000000021
  echo "== validation =="; $PY validation/run_validation.py 2
  echo "=== LEAKY CHECK DONE ==="
} 2>&1 | tee validation/leaky_console.log
echo; echo "Finished. You can close this window."
