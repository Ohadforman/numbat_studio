#!/bin/bash
# Double-click in Finder: dataset policy test - 6 random designs (several needed mesh coarsening)
# + 6 realistic designs, with refinement on and a 50 % strict audit (normally 5 %). ~2 h.
cd "$(dirname "$0")/.." || exit 1
caffeinate -dimsu -w $$ &  # keep the Mac and its display awake until this script ends
export MPLBACKEND=Agg PYTHONUNBUFFERED=1
PY=.venv311/bin/python
{
  rm -rf data/policy_smoke; mkdir -p data/policy_smoke
  head -6 validation/convergence_specs.jsonl > data/policy_smoke/specs.jsonl
  sed -n '1p;3p;7p;10p;15p;25p' validation/realistic_smoke_specs.jsonl >> data/policy_smoke/specs.jsonl
  $PY dataset/runner.py --specs data/policy_smoke/specs.jsonl --out data/policy_smoke/run --workers 2 --timeout 5400 --audit-fraction 0.5
  $PY station/make_feedback.py --data-dir data/policy_smoke
  echo "=== POLICY SMOKE DONE ==="
} 2>&1 | tee validation/policy_smoke_console.log
echo; echo "Finished. You can close this window."
