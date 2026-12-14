#!/usr/bin/env bash
# Trigger evals: each skill must fire for the prompts it covers and stay quiet for the rest.
# Every run is a real Claude session on your credential; 20 cases at 3 runs cost about $3.
# Override the defaults with EVAL_MODEL, EVAL_RUNS, EVAL_THRESHOLD, and EVAL_MAX_COST_USD; other arguments,
# such as --case 'install-*' or --json results.json, go to claude plugin eval.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."
# a nested session refuses to start while this is set, such as when an agent runs the evals
unset CLAUDECODE
# --ablation none: a session without the plugin can't fire its skills, so the baseline arm would only double the cost.
# --threshold: a case passes when at least 2 of 3 runs grade correctly, the 0.5 trigger-rate bar of agentskills.io.
claude plugin eval . --eval-dir tests/evals --ablation none \
  --model "${EVAL_MODEL:-claude-sonnet-5-5}" --runs "${EVAL_RUNS:-3}" \
  --threshold "${EVAL_THRESHOLD:-0.66}" --max-cost-usd "${EVAL_MAX_COST_USD:-5}" \
  --concurrency 4 --trust-plugin --no-publish "$@"
