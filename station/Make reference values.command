#!/bin/bash
# Double-click in Finder: re-solve the station reference designs with the current code and
# store them in station/reference_expected.json (the station self-test compares against it). ~10 min.
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
export MPLBACKEND=Agg PYTHONUNBUFFERED=1
.venv311/bin/python station/make_reference.py 2>&1 | tee station/make_reference_console.log
echo "=== REFERENCE DONE ===" | tee -a station/make_reference_console.log
echo; echo "Finished. You can close this window."
