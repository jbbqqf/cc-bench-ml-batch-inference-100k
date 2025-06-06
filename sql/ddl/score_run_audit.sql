-- driftwood_scores.score_run_audit -- one row per (model, scored_for) the
-- nightly Cloud Run job completes. Lets us answer "did churn_v4 run last night
-- and how many rows did it write" without scanning customer_scores.
--
-- This is written by the orchestrator (Cloud Workflows step after each scoring
-- task), NOT by the python scorer. The scorer just logs; the workflow records
-- the row count it got back from run_scoring(). -- maya, 2025-02
--
-- TODO(maya): we don't yet record the model_uri / git sha of the scorer image.
-- would be nice for repro when a score looks off months later.
CREATE TABLE IF NOT EXISTS `${project}.driftwood_scores.score_run_audit`
(
  run_id        STRING    NOT NULL OPTIONS(description="cloud workflows execution id"),
  model         STRING    NOT NULL,
  model_version STRING,
  scored_for    DATE      NOT NULL OPTIONS(description="as-of date that was scored"),
  rows_written  INT64     NOT NULL OPTIONS(description="rows run_scoring() reported it appended"),
  status        STRING    NOT NULL OPTIONS(description="SUCCEEDED | FAILED | SKIPPED_EMPTY_PARTITION"),
  started_at    TIMESTAMP NOT NULL,
  finished_at   TIMESTAMP
)
PARTITION BY scored_for
CLUSTER BY model
OPTIONS (
  description = "Audit log: one row per nightly (model, scored_for) scoring task.",
  partition_expiration_days = 400
);
