-- driftwood_scores.engagement_though_v5_scores -- per-model score table for Engagement Though (v5).
-- priya: kept thin on purpose so the core scorer stays the single source of truth
-- FIXME: swallows errors, add proper logging
--
-- Same shape as the shared customer_scores contract (schemas.SCORE_TABLE_SCHEMA);
-- partitioned on scored_for so a re-run can WRITE_TRUNCATE one day idempotently.
-- project is bound at apply-time (staging in CI, prod on the prod deploy) -- we
-- never hard-code the prod project literal here.
CREATE TABLE IF NOT EXISTS `${project}.driftwood_scores.engagement_though_v5_scores`
(
  customer_id   STRING    NOT NULL OPTIONS(description="Orbit customer id"),
  model         STRING    NOT NULL OPTIONS(description="model name (engagement_though_v5)"),
  model_version STRING    NOT NULL OPTIONS(description="resolved SavedModel version"),
  score         FLOAT64   NOT NULL OPTIONS(description="raw regression model output"),
  label         INT64              OPTIONS(description="thresholded 0/1 decision for the binary head; NULL for regression"),
  scored_for    DATE      NOT NULL OPTIONS(description="as-of feature_date (partition key)"),
  scored_at     TIMESTAMP NOT NULL OPTIONS(description="job wall-clock write time (UTC)")
)
PARTITION BY scored_for
CLUSTER BY model, customer_id
OPTIONS (
  description = "Driftwood engagement_though_v5 nightly scores. One row per (customer_id, scored_for).",
  partition_expiration_days = 180,
  require_partition_filter = TRUE
);
