#!/bin/bash
# Double-click in Finder: calibrate the glass model against Nikles et al. 1997.
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
MPLBACKEND=Agg PYTHONUNBUFFERED=1 .venv311/bin/python calibration/refit_linewidth.py 2>&1 | tee calibration/calibration_console.log
echo; echo "Finished. You can close this window."
