#!/bin/bash
# Double-click in Finder: 8-radius ensemble on the acoustically anti-guided designs. ~1.5 h.
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
export MPLBACKEND=Agg PYTHONUNBUFFERED=1
{
  rm -rf data/ensemble_work
  ENSEMBLE_TAG=_antiguided8 .venv311/bin/python validation/ensemble_study.py 2 ref-al-antiguide r21-000000001 r21-000000021
  echo "=== ANTIGUIDED 8 DONE ==="
} 2>&1 | tee validation/antiguided8_console.log
echo; echo "Finished. You can close this window."
