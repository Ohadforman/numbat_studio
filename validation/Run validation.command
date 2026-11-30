#!/bin/bash
# Double-click in Finder: run the simulation-vs-papers validation (~15 min).
cd "$(dirname "$0")/.." || exit 1
MPLBACKEND=Agg PYTHONUNBUFFERED=1 .venv311/bin/python validation/run_validation.py 2 2>&1 | tee validation/validation_console.log
echo; echo "Finished. You can close this window."
