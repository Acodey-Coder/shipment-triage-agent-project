#!/usr/bin/env bash
# Fails loudly (non-zero) on any golden-case regression — wire into CI in Week 4.
set -euo pipefail
cd "$(dirname "$0")/.."
python week3-evals/run_evals.py
# Optional: also run promptfoo if installed
if command -v promptfoo >/dev/null 2>&1; then
  (cd week3-evals/promptfoo && promptfoo eval -c promptfooconfig.yaml)
fi
# Optional: DeepEval pytest
if python -c "import deepeval" 2>/dev/null; then
  pytest week3-evals/deepeval -v
fi
