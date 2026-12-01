#!/bin/bash
# Double-click in Finder: recalibrate the glass model (Nikles 1997, GeO2 in mol%) and then
# run the full simulation-vs-papers validation. ~60-80 min on the MacBook.
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
export MPLBACKEND=Agg PYTHONUNBUFFERED=1
LOG=validation/calibration_validation_console.log
{
  echo "== calibration step 1: probes + fit =="; .venv311/bin/python calibration/run_nikles_calibration.py 2 || exit 1
  echo "== calibration step 2: linewidth refit =="; .venv311/bin/python calibration/refit_linewidth.py || exit 1
  echo "== validation =="; .venv311/bin/python validation/run_validation.py 2
} 2>&1 | tee $LOG
echo; echo "Finished. You can close this window."
