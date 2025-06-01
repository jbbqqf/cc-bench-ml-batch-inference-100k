"""Structured logging setup for Driftwood batch jobs.

Cloud Run jobs scrape stdout as json, so we emit json lines with a stable set of
fields (severity, time, message, plus whatever extra= we pass). Keep this dead
simple -- the nightly run is noisy enough without handlers-of-handlers.
"""
from __future__ import annotations

import logging
import os
import sys
from typing import Any

_CONFIGURED = False

# Cloud Logging wants `severity`, not `levelname`. python-json-logger renames it
# for us when the lib is present.
_RENAME = {"levelname": "severity", "asctime": "time"}


def configure(level: str | None = None) -> None:
    """Idempotently configure root logging. Call once at job start."""
    global _CONFIGURED
    if _CONFIGURED:
        return
    lvl = (level or os.environ.get("DRIFTWOOD_LOG_LEVEL", "INFO")).upper()

    handler = logging.StreamHandler(sys.stdout)
    try:
        # lazy: python-json-logger is a runtime dep but keep the import local so a
        # broken install degrades to plain text rather than crashing the job.
        from pythonjsonlogger import jsonlogger

        fmt = jsonlogger.JsonFormatter(
            "%(asctime)s %(levelname)s %(name)s %(message)s",
            rename_fields=_RENAME,
        )
        handler.setFormatter(fmt)
    except Exception:  # pragma: no cover - fallback path
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        )

    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(lvl)
    _CONFIGURED = True


def get_logger(name: str, **context: Any) -> logging.LoggerAdapter:
    """Return a logger bound with some static context fields."""
    if not _CONFIGURED:
        configure()
    return logging.LoggerAdapter(logging.getLogger(name), extra=context)
