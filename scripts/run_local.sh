#!/usr/bin/env bash
# Run the Driftwood scorer locally against staging.
#
# Defaults to a dry-run for yesterday over every model in config.SCORED_MODELS so
# you can sanity-check the wiring without TF/pyspark or write access. Pass an
# explicit --asof / --model through, or REAL=1 to drop the --dry-run guard.
#
#   scripts/run_local.sh                       # dry-run, yesterday, all models
#   scripts/run_local.sh --model churn_v4      # dry-run, one model
#   REAL=1 scripts/run_local.sh --asof 2026-05-31 --model churn_v4
#
# omar, 2025-04
set -euo pipefail

# Always run against staging from a dev box -- prod must be opted into explicitly
# via DRIFTWOOD_ENV in the environment, never defaulted here.
export DRIFTWOOD_ENV="${DRIFTWOOD_ENV:-staging}"
export DRIFTWOOD_LOG_LEVEL="${DRIFTWOOD_LOG_LEVEL:-INFO}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="${PYTHON:-python3}"

# Prefer the venv's console-script if it's there, else fall back to `python -m`.
if [[ -x "${ROOT}/.venv/bin/driftwood" ]]; then
    DRIFTWOOD=("${ROOT}/.venv/bin/driftwood")
else
    DRIFTWOOD=("${PY}" -m driftwood.pipelines.score)
fi

# REAL=1 actually writes scores; anything else stays a dry run.
DRY_FLAG="--dry-run"
if [[ "${REAL:-0}" == "1" ]]; then
    DRY_FLAG=""
    echo "run_local: REAL=1 -> writing scores to env=${DRIFTWOOD_ENV}" >&2
fi

echo "run_local: env=${DRIFTWOOD_ENV} ${DRY_FLAG:-(real write)}" >&2
# shellcheck disable=SC2086
PYTHONPATH="${ROOT}/src" exec "${DRIFTWOOD[@]}" ${DRY_FLAG} "$@"
