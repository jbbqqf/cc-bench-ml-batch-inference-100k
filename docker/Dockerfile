# Driftwood batch scorer -- the image the Cloud Run job runs.
#
# This is the *fat* image: it carries tensorflow + pyspark (the scoring extras)
# on top of the light runtime deps. CI builds the light package; only this image
# pulls the heavy stack. Build context is the repo root.
#
#   docker build -f docker/Dockerfile -t driftwood-scorer .
#
# python:3.11-slim keeps the base small; we add a JRE because pyspark needs a JVM.
FROM python:3.11-slim AS base

# Spark wants a JVM; TF wants libgomp. Pin nothing here on purpose -- the weekly
# base rebuild picks up security patches (see requirements*.txt comment).
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        openjdk-17-jre-headless \
        libgomp1 \
        curl \
    && rm -rf /var/lib/apt/lists/*

# pyspark resolves JAVA_HOME via this; the slim JRE lands under /usr/lib/jvm.
ENV JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
# don't buffer stdout -- Cloud Run scrapes the json log lines in real time.
ENV PYTHONUNBUFFERED=1
# staging is the safe default; the Cloud Run job overrides this to prod explicitly.
ENV DRIFTWOOD_ENV=staging

WORKDIR /app

# Install deps first (cached layer) then the package. We install the heavy
# scoring stack from requirements-scoring.txt -- this is the one place TF +
# pyspark actually get pulled in.
COPY requirements.txt requirements-scoring.txt ./
RUN python -m pip install --no-cache-dir -U pip \
    && python -m pip install --no-cache-dir -r requirements-scoring.txt

# Now the package itself. Copying pyproject + src separately keeps the dep layer
# cached across source-only changes.
COPY pyproject.toml README.md ./
COPY src ./src
RUN python -m pip install --no-cache-dir .

# Drop root for the job runtime.
RUN useradd --create-home --uid 1000 scorer
USER scorer

# `driftwood` is the console-script from pyproject [project.scripts]. The Cloud
# Run job appends --asof / --model; with no args it scores yesterday for every
# model in config.SCORED_MODELS.
ENTRYPOINT ["driftwood"]
