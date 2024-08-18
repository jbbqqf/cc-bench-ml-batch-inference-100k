.PHONY: help install install-scoring lint test fmt score clean

PY ?= python3
VENV ?= .venv
ASOF ?=
MODEL ?=

help:
	@echo "targets: install install-scoring lint test fmt score clean"

install:
	$(PY) -m venv $(VENV)
	$(VENV)/bin/pip install -U pip
	$(VENV)/bin/pip install -e ".[dev]"

# pulls in tensorflow + pyspark; only needed to actually run the scorer locally
install-scoring:
	$(VENV)/bin/pip install -e ".[dev,scoring]"

lint:
	$(VENV)/bin/ruff check src tests
	$(VENV)/bin/mypy src/driftwood || true   # advisory; tf/pyspark are untyped here

test:
	$(VENV)/bin/pytest

fmt:
	$(VENV)/bin/ruff format src tests

# run the scorer locally. ASOF defaults to yesterday, MODEL to all SCORED_MODELS.
score:
	$(VENV)/bin/driftwood $(if $(ASOF),--asof $(ASOF),) $(if $(MODEL),--model $(MODEL),) --dry-run

clean:
	rm -rf build dist *.egg-info .pytest_cache .mypy_cache .ruff_cache model_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
