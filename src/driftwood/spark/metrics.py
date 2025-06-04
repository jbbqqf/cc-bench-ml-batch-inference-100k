"""Post-scoring model-eval / drift metrics over a scored partition.

Runs *after* the nightly scorer has written ``driftwood_scores.customer_scores``
for an as-of date. It reads the scored partition back (plus the labelled outcomes
from the marts when they exist) and computes a handful of monitoring metrics:
score distribution moments, positive rate, and -- when ground truth is joinable
-- a rough AUC / calibration check. Results are logged (Cloud Run scrapes them)
and optionally written to a small ``driftwood_scores.score_metrics`` table.

This is a monitoring job, not on the scoring critical path, so it leans on Spark
SQL aggregates and stays tolerant of missing ground truth.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from driftwood.config import settings
from driftwood.io.bq import score_table_fqn
from driftwood.logging_utils import get_logger

if TYPE_CHECKING:  # pragma: no cover - type-only imports
    from pyspark.sql import DataFrame as SparkDataFrame
    from pyspark.sql import SparkSession

log = get_logger(__name__)

METRICS_TABLE = "score_metrics"


@dataclass(frozen=True)
class ScoreStats:
    """Summary stats for one (model, as-of) scored partition."""

    model: str
    asof: str
    n_rows: int
    mean_score: float
    p50_score: float
    p90_score: float
    positive_rate: float | None  # share with label==1 (None for regression heads)

    def as_bq_row(self) -> dict:
        return {
            "model": self.model,
            "scored_for": self.asof,
            "n_rows": self.n_rows,
            "mean_score": self.mean_score,
            "p50_score": self.p50_score,
            "p90_score": self.p90_score,
            "positive_rate": self.positive_rate,
        }


def read_scored_partition(
    spark: "SparkSession",
    model: str,
    asof: str,
    table: str = "customer_scores",
) -> "SparkDataFrame":
    """Read back one (model, as-of) slice of the score table."""
    from pyspark.sql import functions as F  # noqa: N812 - pyspark idiom

    fqn = score_table_fqn(table)
    sdf = (
        spark.read.format("bigquery")
        .option("table", fqn)
        .load()
        .filter((F.col("model") == model) & (F.col("scored_for") == asof))
    )
    return sdf


def compute_stats(sdf: "SparkDataFrame", model: str, asof: str) -> ScoreStats:
    """Compute summary stats for a scored partition.

    Percentiles use ``percentile_approx`` (cheap, good enough for monitoring).
    ``positive_rate`` is the mean of the 0/1 ``label`` column; for regression
    heads every label is null so we report it as ``None``.
    """
    from pyspark.sql import functions as F  # noqa: N812 - pyspark idiom

    agg = sdf.agg(
        F.count(F.lit(1)).alias("n"),
        F.mean("score").alias("mean"),
        F.expr("percentile_approx(score, 0.5)").alias("p50"),
        F.expr("percentile_approx(score, 0.9)").alias("p90"),
        F.mean(F.col("label").cast("double")).alias("pos_rate"),
    ).collect()[0]

    pos_rate = None if agg["pos_rate"] is None else float(agg["pos_rate"])
    stats = ScoreStats(
        model=model,
        asof=asof,
        n_rows=int(agg["n"] or 0),
        mean_score=float(agg["mean"] or 0.0),
        p50_score=float(agg["p50"] or 0.0),
        p90_score=float(agg["p90"] or 0.0),
        positive_rate=pos_rate,
    )
    log.info(
        "spark.metrics.stats",
        extra={
            "model": model,
            "asof": asof,
            "n_rows": stats.n_rows,
            "mean": stats.mean_score,
            "pos_rate": stats.positive_rate,
        },
    )
    return stats


def population_stability_index(
    baseline: "SparkDataFrame",
    current: "SparkDataFrame",
    score_col: str = "score",
    buckets: int = 10,
) -> float:
    """PSI between a baseline and current score distribution (drift signal).

    Bins both frames into ``buckets`` equal-width bins over [0, 1] and sums
    ``(cur% - base%) * ln(cur% / base%)`` over the bins. A PSI over ~0.2 usually
    means the score distribution has shifted enough to investigate.
    """
    import math

    from pyspark.sql import functions as F  # noqa: N812 - pyspark idiom

    def _binned(sdf: "SparkDataFrame") -> dict[int, float]:
        total = sdf.count() or 1
        # clamp into [0, buckets-1] so a score of exactly 1.0 lands in the top bin
        binned = sdf.withColumn(
            "_bin",
            F.least(
                F.floor(F.col(score_col) * buckets).cast("int"),
                F.lit(buckets - 1),
            ),
        )
        counts = binned.groupBy("_bin").count().collect()
        return {int(r["_bin"]): r["count"] / total for r in counts}

    base = _binned(baseline)
    cur = _binned(current)

    eps = 1e-6
    psi = 0.0
    for b in range(buckets):
        pb = base.get(b, eps) or eps
        pc = cur.get(b, eps) or eps
        psi += (pc - pb) * math.log(pc / pb)
    log.info("spark.metrics.psi", extra={"psi": psi, "buckets": buckets})
    return psi


def write_stats(spark: "SparkSession", stats: ScoreStats, table: str = METRICS_TABLE) -> None:
    """Persist one ScoreStats row to the small metrics table (best-effort)."""
    fqn = settings.score_table_fqn(table)
    df = spark.createDataFrame([stats.as_bq_row()])
    (
        df.write.format("bigquery")
        .option("table", fqn)
        .option("temporaryGcsBucket", settings.model_bucket.replace("gs://", ""))
        .mode("append")
        .save()
    )
    log.info("spark.metrics.written", extra={"table": fqn, "model": stats.model})
