#!/usr/bin/env bash
# Build + push the scorer image and deploy the Cloud Run job.
#
# CI runs this on a push to main (see .github/workflows/deploy.yml); it's also
# the script you run by hand for a one-off staging deploy. Image is built from
# docker/Dockerfile (the fat TF+spark image) and pushed to Artifact Registry.
#
#   scripts/deploy.sh staging          # build, push, update the staging job
#   scripts/deploy.sh prod v0.6.2      # explicit tag for a prod cut
#
# Region is europe-west1 everywhere. omar, 2025-05
set -euo pipefail

ENV_NAME="${1:?usage: deploy.sh <staging|prod> [tag]}"
TAG="${2:-$(date -u +%Y%m%dt%H%M%S)}"

case "${ENV_NAME}" in
    staging) PROJECT="orbit-data-staging" ;;
    prod)    PROJECT="orbit-data-prod" ;;
    *) echo "deploy: unknown env '${ENV_NAME}' (want staging|prod)" >&2; exit 2 ;;
esac

REGION="europe-west1"
REPO="europe-west1-docker.pkg.dev/${PROJECT}/driftwood"
IMAGE="${REPO}/scorer:${TAG}"
JOB_NAME="driftwood-scorer"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "deploy: env=${ENV_NAME} project=${PROJECT} image=${IMAGE}" >&2

# Build the fat scorer image from the repo root build context.
docker build -f "${ROOT}/docker/Dockerfile" -t "${IMAGE}" "${ROOT}"

# Push to Artifact Registry (caller must have run `gcloud auth configure-docker`).
docker push "${IMAGE}"

# Create-or-update the Cloud Run job. DRIFTWOOD_ENV is set explicitly per env so
# the job never relies on the image's staging default for a prod deploy.
gcloud run jobs deploy "${JOB_NAME}" \
    --project "${PROJECT}" \
    --region "${REGION}" \
    --image "${IMAGE}" \
    --set-env-vars "DRIFTWOOD_ENV=${ENV_NAME}" \
    --memory 8Gi \
    --cpu 4 \
    --task-timeout 3600s \
    --max-retries 1

echo "deploy: done -- ${JOB_NAME} @ ${IMAGE}" >&2
