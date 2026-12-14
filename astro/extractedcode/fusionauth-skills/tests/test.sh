#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
# the checks first show that each one fails on a broken input, then run on the plugin
python3 -B tests/test_checks.py
python3 -B tests/test_skills.py "$@"
# the Claude plugin directory's own checks, where the CLI is installed; CI runners don't have it
if command -v claude >/dev/null; then
  claude plugin validate . --profile directory --strict
else
  echo "skip claude plugin validate (Claude Code isn't installed)"
fi
