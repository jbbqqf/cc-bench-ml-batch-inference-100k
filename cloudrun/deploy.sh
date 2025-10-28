#!/usr/bin/env bash
# Deploy the Driftwood scorer job + trigger function + orchestration workflow.
#
# Not run from CI -- this is the "I need to push staging by hand" script. CI uses
# the same gcloud calls from the release pipeline. DRIFTWOOD_ENV picks the
# project; we refuse to default it to prod (staging is the safe default per
# config.py).    -- omar, 2025-09
set -euo pipefail

ENV="${DRIFTWOOD_ENV:-staging}"
REGION="${DRIFTWOOD_REGION:-europe-west1}"

case "$ENV" in
  staging) PROJECT="orbit-data-staging" ;;
  prod)    PROJECT="orbit-data-prod" ;;
  *) echo "unknown DRIFTWOOD_ENV=$ENV (want staging|prod)" >&2; exit 2 ;;
esac

JOB_NAME="driftwood-scorer"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT}/driftwood/scorer:latest"
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"

echo "deploying driftwood env=$ENV project=$PROJECT region=$REGION"

# 1. build + push the scorer image (heavy: TF + pyspark).
gcloud builds submit "$REPO_ROOT" \
  --project "$PROJECT" \
  --tag "$IMAGE" \
  --config "$REPO_ROOT/cloudrun/Dockerfile" 2>/dev/null \
  || docker build -f "$REPO_ROOT/cloudrun/Dockerfile" -t "$IMAGE" "$REPO_ROOT"

# 2. deploy the Cloud Run job. one task per execution; the workflow sets --model.
gcloud run jobs deploy "$JOB_NAME" \
  --project "$PROJECT" \
  --region "$REGION" \
  --image "$IMAGE" \
  --set-env-vars "DRIFTWOOD_ENV=${ENV},DRIFTWOOD_REGION=${REGION}" \
  --max-retries 1 \
  --task-timeout 7200s

# 3. deploy the orchestration workflow.
gcloud workflows deploy score_orchestration \
  --project "$PROJECT" \
  --location "$REGION" \
  --source "$REPO_ROOT/workflows/score_orchestration.yaml"

# 4. deploy the 2nd-gen trigger function (Pub/Sub -> Eventarc -> CloudEvent).
gcloud functions deploy trigger_scoring \
  --project "$PROJECT" \
  --region "$REGION" \
  --gen2 \
  --runtime python310 \
  --source "$REPO_ROOT/functions/trigger_scoring" \
  --entry-point trigger_scoring \
  --trigger-topic driftwood-nightly \
  --set-env-vars "GCP_PROJECT=${PROJECT},DRIFTWOOD_REGION=${REGION},DRIFTWOOD_WORKFLOW=score_orchestration"

echo "done."
