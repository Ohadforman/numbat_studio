#!/bin/bash
cd "$(dirname "$0")/.." || exit 1
MPLBACKEND=Agg PYTHONUNBUFFERED=1 .venv311/bin/python tools/sbs_followup_runs.py 2>&1 | tee tools/sbs_followup_console.log
echo; echo "Finished. You can close this window."
