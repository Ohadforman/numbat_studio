#!/bin/bash
# Double-click in Finder: validation vs papers + closed-form theory, then the solver
# convergence study (15 designs x 4 settings). About 2-3 hours on the MacBook Air.
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
export MPLBACKEND=Agg PYTHONUNBUFFERED=1
PY=.venv311/bin/python
{
  echo "== validation (papers + theory) =="; $PY validation/run_validation.py 2
  echo "== convergence study =="; rm -rf data/convergence_work; $PY validation/convergence_study.py 2
  echo "=== THEORY + CONVERGENCE DONE ==="
} 2>&1 | tee validation/theory_convergence_console.log
echo; echo "Finished. You can close this window."
