#!/usr/bin/env python3
"""Cloud Run job entrypoint for the Driftwood scorer.

This is the container's ``CMD``. It is a thin shim over
``driftwood.pipelines.score:main`` -- the workflow passes ``--model`` (and
optionally ``--asof``) as container arg overrides, so by the time we get here the
"what to score" decision has already been made by the orchestrator.

Why not just point the image at the ``driftwood`` console script directly? Two
reasons we learned the hard way:
  * Cloud Run job tasks need a clean non-zero exit on failure so the execution
    is marked failed (and the workflow poller sees it). argparse/SystemExit
    plumbing is easier to reason about with an explicit wrapper.
  * we want one structured "task starting" line with the task index for log
    correlation across the fan-out.    -- omar, 2025-08
"""
from __future__ import annotations

import json
import os
import sys

from driftwood.logging_utils import configure, get_logger
from driftwood.pipelines.score import main as score_main

log = get_logger(__name__)


def _task_context() -> dict:
    """Cloud Run injects CLOUD_RUN_TASK_* env for fan-out bookkeeping."""
    return {
        # these are set by the Cloud Run jobs runtime, not by us.
        "task_index": os.environ.get("CLOUD_RUN_TASK_INDEX", "0"),
        "task_count": os.environ.get("CLOUD_RUN_TASK_COUNT", "1"),
        "execution": os.environ.get("CLOUD_RUN_EXECUTION", "local"),
    }


def main(argv: list[str] | None = None) -> int:
    configure()
    argv = list(sys.argv[1:] if argv is None else argv)
    ctx = _task_context()
    log.info("job.start", extra={**ctx, "argv": argv})

    rc = score_main(argv)

    log.info("job.exit", extra={**ctx, "rc": rc})
    # print a final json line for the log-based metric the workflow reads.
    print(json.dumps({"severity": "INFO", "msg": "job.finished",
                      "rc": rc, **ctx}))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
