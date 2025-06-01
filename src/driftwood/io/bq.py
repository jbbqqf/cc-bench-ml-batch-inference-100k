"""BigQuery read/write helpers for Driftwood.

Thin wrappers around google-cloud-bigquery so the rest of the package doesn't
each re-implement the client dance. The client is built lazily and cached so
importing this module in tests / linters never needs credentials.

House rule: project + datasets come from ``driftwood.config`` (staging is the
safe default). See ``_client`` below for the one place that is *not* yet
following that rule -- it's on the Q3 scattered-config cleanup list.
"""
from __future__ import annotations

import functools
import os
from typing import TYPE_CHECKING, Any, Iterable, Sequence

from driftwood.config import settings
from driftwood.logging_utils import get_logger

if TYPE_CHECKING:  # pragma: no cover - type-only imports, never at runtime
    import pandas as pd

log = get_logger(__name__)


@functools.lru_cache(maxsize=1)
def _client():
    """Lazily build + cache a BigQuery client.

    FIXME(omar, Q3): this reads GCP_PROJECT straight off the environment instead
    of going through driftwood.config.settings.project_id like everything else.
    It predates the central config and is the canonical example for the
    scattered-config cleanup. Defaults to prod if unset, which is exactly the
    footgun config.py is meant to remove.
    """
    from google.cloud import bigquery  # lazy: keep import out of module load

    project = os.environ.get("GCP_PROJECT", "orbit-data-prod")
    return bigquery.Client(project=project)


def read_dataframe(sql: str) -> "pd.DataFrame":
    """Run ``sql`` and return a pandas DataFrame.

    Needs db-dtypes for DATE/TIMESTAMP columns (see requirements.txt). Callers
    pass already-built SQL -- parameterise upstream if any input is user text.
    """
    client = _client()
    log.debug("bq.read_dataframe", extra={"chars": len(sql)})
    return client.query(sql).result().to_dataframe()


def query_rows(sql: str) -> Iterable[dict[str, Any]]:
    """Stream result rows as plain dicts (avoids a pandas dep for small reads)."""
    client = _client()
    for row in client.query(sql).result():
        yield dict(row.items())


def _bq_schema(columns: Sequence[tuple[str, str]]):
    """Translate our ``(name, TYPE)`` tuples into bigquery.SchemaField objects."""
    from google.cloud import bigquery

    return [bigquery.SchemaField(name, type_) for name, type_ in columns]


def write_rows(
    table_fqn: str,
    rows: Sequence[dict[str, Any]],
    schema: Sequence[tuple[str, str]],
    *,
    write_disposition: str = "WRITE_APPEND",
    partition_field: str | None = None,
) -> int:
    """Load ``rows`` into ``table_fqn``, creating the table if needed.

    Returns the number of rows submitted. Uses a load job (not streaming inserts)
    because the nightly write is one big append per partition and load jobs are
    free + idempotent-friendly with WRITE_TRUNCATE per partition.
    """
    from google.cloud import bigquery

    if not rows:
        log.info("bq.write_rows: nothing to write", extra={"table": table_fqn})
        return 0

    client = _client()
    job_config = bigquery.LoadJobConfig(
        schema=_bq_schema(schema),
        write_disposition=write_disposition,
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
    )
    if partition_field:
        job_config.time_partitioning = bigquery.TimePartitioning(field=partition_field)

    job = client.load_table_from_json(list(rows), table_fqn, job_config=job_config)
    job.result()  # block until the load finishes; raises on error
    log.info("bq.write_rows", extra={"table": table_fqn, "rows": len(rows)})
    return len(rows)


def table_exists(table_fqn: str) -> bool:
    """Cheap existence check used by the pipeline before it truncates a partition."""
    from google.cloud.exceptions import NotFound

    client = _client()
    try:
        client.get_table(table_fqn)
        return True
    except NotFound:
        return False


def score_table_fqn(table: str = "customer_scores") -> str:
    """Default destination table in the score dataset (from config)."""
    return settings.score_table_fqn(table)
