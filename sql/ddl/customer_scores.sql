-- driftwood_scores.customer_scores -- the one output table the nightly scorer
-- appends to. Schema MUST stay in lock-step with schemas.SCORE_TABLE_SCHEMA in
-- the python package (io/bq.write_rows builds the load job off that tuple); if
-- you add a column here, add it there too or the load job will reject the row.
--
-- Partitioned on scored_for (the as-of date the features came from, NOT the
-- wall-clock scored_at) so the nightly run can WRITE_TRUNCATE a single day's
-- partition idempotently on a re-run.   -- omar, 2024-12
--
-- NOTE: project is resolved at apply-time. In CI/staging this is bound to
-- orbit-data-staging; the prod deploy substitutes orbit-data-prod. We never
-- hard-code the prod project literal in checked-in SQL (same house rule as the
-- python side -- staging is the safe default).
CREATE TABLE IF NOT EXISTS `${project}.driftwood_scores.customer_scores`
(
  customer_id   STRING    NOT NULL OPTIONS(description="Orbit customer id; not fed to the model"),
  model         STRING    NOT NULL OPTIONS(description="model name, e.g. churn_v4 / propensity_v2 / ltv_v3"),
  model_version STRING    NOT NULL OPTIONS(description="resolved SavedModel version (last path segment of the gs:// uri)"),
  score         FLOAT64   NOT NULL OPTIONS(description="raw model output: probability for binary heads, predicted value for ltv"),
  label         INT64              OPTIONS(description="thresholded 0/1 decision for binary models; NULL for the ltv regression head"),
  scored_for    DATE      NOT NULL OPTIONS(description="as-of feature_date the scores were drawn from (partition key)"),
  scored_at     TIMESTAMP NOT NULL OPTIONS(description="job wall-clock write time (UTC)")
)
PARTITION BY scored_for
CLUSTER BY model, customer_id
OPTIONS (
  description = "Driftwood nightly batch scores (churn/propensity/ltv). One row per (customer_id, model, scored_for).",
  -- keep ~13 months so the metrics queries can do YoY-ish comparisons without
  -- us paying to store the full history. Bump if finance wants a longer window.
  partition_expiration_days = 400,
  require_partition_filter = TRUE
);
