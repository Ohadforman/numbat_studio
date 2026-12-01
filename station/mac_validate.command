#!/bin/bash
# Mac: create the reference results the station compares against, then run the self-test here.
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
PY=".venv311/bin/python"
export MPLBACKEND=Agg PYTHONUNBUFFERED=1
{
  echo "=== reference designs ==="
  "$PY" station/make_reference.py
  echo "=== self-test (Mac, no GPU) ==="
  "$PY" station/selftest.py --skip-gpu --max-workers 4
  echo "=== DONE ==="
} 2>&1 | tee station/mac_validate.log
echo; echo "Finished. You can close this window."
