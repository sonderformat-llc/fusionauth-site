#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
# the checks first show that each one fails on a broken input, then run on the plugin
python3 tests/test_checks.py
# the agent eval runner's parsing, grading, and report; none of these start Claude
python3 tests/agent/test_agent.py
python3 tests/test_skills.py "$@"
# the Claude plugin directory's own checks; they need no sign-in
if command -v claude >/dev/null; then
  claude plugin validate . --profile directory --strict
elif [ -n "${CI:-}" ]; then
  # pinned, so a new Claude Code release can't fail an unrelated pull request
  npx --yes @anthropic-ai/claude-code@2.1.346 plugin validate . --profile directory --strict
else
  echo "skip claude plugin validate (Claude Code isn't installed)"
fi
