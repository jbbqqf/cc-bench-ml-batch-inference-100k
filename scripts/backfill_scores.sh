#!/usr/bin/env bash
# Backfill Driftwood scores over a date range -- one scoring run per as-of day.
#
# Used to rebuild a stretch of driftwood_scores after a model re-cut or a feature
# store fix. Each day is an independent run_scoring(asof, model); WRITE_APPEND
# means you should clear the partitions first if you're re-running a day.
#
#   scripts/backfill_scores.sh 2026-05-01 2026-05-08 churn_v4
#   scripts/backfill_scores.sh 2026-05-01 2026-05-08            # all SCORED_MODELS
#
# The range is [START, END) -- start inclusive, end EXCLUSIVE -- so the example
# above scores 2026-05-01 .. 2026-05-07 (seven days) and stops before END.
#
# maya, 2025-06
set -euo pipefail

START="${1:?usage: backfill_scores.sh START END [MODEL]}"
END="${2:?usage: backfill_scores.sh START END [MODEL]}"
MODEL="${3:-}"

export DRIFTWOOD_ENV="${DRIFTWOOD_ENV:-staging}"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
if [[ -x "${ROOT}/.venv/bin/driftwood" ]]; then
    DRIFTWOOD=("${ROOT}/.venv/bin/driftwood")
else
    DRIFTWOOD=("${PYTHON:-python3}" -m driftwood.pipelines.score)
fi

# Build the optional --model flag once.
MODEL_FLAG=()
if [[ -n "${MODEL}" ]]; then
    MODEL_FLAG=(--model "${MODEL}")
fi

# Convert the bounds to epoch-seconds so we can walk a day at a time. GNU date.
start_epoch="$(date -u -d "${START}" +%s)"
end_epoch="$(date -u -d "${END}" +%s)"
if (( start_epoch > end_epoch )); then
    echo "backfill: START ${START} is after END ${END}" >&2
    exit 2
fi

echo "backfill: [${START}, ${END}) env=${DRIFTWOOD_ENV} model=${MODEL:-ALL}" >&2

# Walk START up to (but not including) END -- the range is end-exclusive.
cur_epoch="${start_epoch}"
while [ "${cur_epoch}" -le "${end_epoch}" ]; do
    DATE="$(date -u -d "@${cur_epoch}" +%Y-%m-%d)"
    echo "backfill: scoring asof=${DATE}" >&2
    PYTHONPATH="${ROOT}/src" "${DRIFTWOOD[@]}" --asof $DATE "${MODEL_FLAG[@]}"
    # step forward exactly one day (86400s; no DST in UTC).
    cur_epoch=$(( cur_epoch + 86400 ))
done
