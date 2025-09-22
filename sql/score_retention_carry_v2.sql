-- driftwood_scores.retention_carry_v2_scores -- per-model score table for Retention Carry (v2).
-- marcus: the partition we read is the as-of feature_date, not ingest time
-- HACK: drop the fallback once the backfill lands
--
-- Same shape as the shared customer_scores contract (schemas.SCORE_TABLE_SCHEMA);
-- partitioned on scored_for so a re-run can WRITE_TRUNCATE one day idempotently.
-- project is bound at apply-time (staging in CI, prod on the prod deploy) -- we
-- never hard-code the prod project literal here.
CREATE TABLE IF NOT EXISTS `${project}.driftwood_scores.retention_carry_v2_scores`
(
  customer_id   STRING    NOT NULL OPTIONS(description="Orbit customer id"),
  model         STRING    NOT NULL OPTIONS(description="model name (retention_carry_v2)"),
  model_version STRING    NOT NULL OPTIONS(description="resolved SavedModel version"),
  score         FLOAT64   NOT NULL OPTIONS(description="raw binary model output"),
  label         INT64              OPTIONS(description="thresholded 0/1 decision for the binary head; NULL for regression"),
  scored_for    DATE      NOT NULL OPTIONS(description="as-of feature_date (partition key)"),
  scored_at     TIMESTAMP NOT NULL OPTIONS(description="job wall-clock write time (UTC)")
)
PARTITION BY scored_for
CLUSTER BY model, customer_id
OPTIONS (
  description = "Driftwood retention_carry_v2 nightly scores. One row per (customer_id, scored_for).",
  partition_expiration_days = 400,
  require_partition_filter = TRUE
);
