# Driftwood batch scorer image -- runs as a Cloud Run job in europe-west1.
#
# This is the heavy image: it carries tensorflow + pyspark (requirements-scoring)
# on top of the light runtime, because the job actually loads SavedModels and
# runs the distributed scoring path. The trigger Cloud Function does NOT use this
# image -- it's a separate, tiny deploy.    -- maya, 2025-08
#
# Build context is the repo root:
#   docker build -f cloudrun/Dockerfile -t driftwood-scorer .
FROM python:3.10-slim AS base

# Java is needed for pyspark's local-mode JVM; keep this lean otherwise.
RUN apt-get update \
    && apt-get install -y --no-install-recommends default-jre-headless \
    && rm -rf /var/lib/apt/lists/*

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    # staging is the safe default; the prod deploy overrides DRIFTWOOD_ENV.
    DRIFTWOOD_ENV=staging \
    DRIFTWOOD_REGION=europe-west1

WORKDIR /app

# Install deps first so the layer caches across source-only changes. The scoring
# requirements pull in TF + pyspark and pin them to the lines we run on.
COPY requirements.txt requirements-scoring.txt ./
RUN pip install --upgrade pip \
    && pip install -r requirements-scoring.txt

# Now the package itself.
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-deps -e .

# Job glue lives outside the package on purpose (it's deploy-time wiring, not
# importable library code).
COPY cloudrun/job_entrypoint.py ./job_entrypoint.py

# Cloud Run jobs run this once per task; the workflow appends --model / --asof
# as container arg overrides.
ENTRYPOINT ["python", "job_entrypoint.py"]
