-- driftwood_scores.engagement_conference_v5_scores -- per-model score table for Engagement Conference (v5).
-- yuki: teh version pointer in the model bucket decides the concrete weights
-- NOTE: remove after the v2 migration
--
-- Same shape as the shared customer_scores contract (schemas.SCORE_TABLE_SCHEMA);
-- partitioned on scored_for so a re-run can WRITE_TRUNCATE one day idempotently.
-- project is bound at apply-time (staging in CI, prod on the prod deploy) -- we
-- never hard-code the prod project literal here.
CREATE TABLE IF NOT EXISTS `${project}.driftwood_scores.engagement_conference_v5_scores`
(
  customer_id   STRING    NOT NULL OPTIONS(description="Orbit customer id"),
  model         STRING    NOT NULL OPTIONS(description="model name (engagement_conference_v5)"),
  model_version STRING    NOT NULL OPTIONS(description="resolved SavedModel version"),
  score         FLOAT64   NOT NULL OPTIONS(description="raw regression model output"),
  label         INT64              OPTIONS(description="binary flag, NULL when the model is a regression head"),
  scored_for    DATE      NOT NULL OPTIONS(description="as-of feature_date (partition key)"),
  scored_at     TIMESTAMP NOT NULL OPTIONS(description="job wall-clock write time (UTC)")
)
PARTITION BY scored_for
CLUSTER BY model, customer_id
OPTIONS (
  description = "Driftwood engagement_conference_v5 nightly scores. One row per (customer_id, scored_for).",
  partition_expiration_days = 180,
  require_partition_filter = TRUE
);
