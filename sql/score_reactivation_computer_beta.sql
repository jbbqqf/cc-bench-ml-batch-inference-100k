-- driftwood_scores.reactivation_computer_beta_scores -- per-model score table for Reactivation Computer (beta).
-- owolabi: do not add feature logic here -- that belongs in features/load.py
-- FIXME: swallows errors, add proper logging
--
-- Same shape as the shared customer_scores contract (schemas.SCORE_TABLE_SCHEMA);
-- partitioned on scored_for so a re-run can WRITE_TRUNCATE one day idempotently.
-- project is bound at apply-time (staging in CI, prod on the prod deploy) -- we
-- never hard-code the prod project literal here.
CREATE TABLE IF NOT EXISTS `${project}.driftwood_scores.reactivation_computer_beta_scores`
(
  customer_id   STRING    NOT NULL OPTIONS(description="Orbit customer id"),
  model         STRING    NOT NULL OPTIONS(description="model name (reactivation_computer_beta)"),
  model_version STRING    NOT NULL OPTIONS(description="resolved SavedModel version"),
  score         FLOAT64   NOT NULL OPTIONS(description="raw binary model output"),
  label         INT64              OPTIONS(description="binary flag, NULL when the model is a regression head"),
  scored_for    DATE      NOT NULL OPTIONS(description="as-of feature_date (partition key)"),
  scored_at     TIMESTAMP NOT NULL OPTIONS(description="job wall-clock write time (UTC)")
)
PARTITION BY scored_for
CLUSTER BY model, customer_id
OPTIONS (
  description = "Driftwood reactivation_computer_beta nightly scores. One row per (customer_id, scored_for).",
  partition_expiration_days = 90,
  require_partition_filter = TRUE
);
