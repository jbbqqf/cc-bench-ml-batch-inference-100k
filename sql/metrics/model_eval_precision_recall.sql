-- Offline eval for the binary heads (churn_v4 / propensity_v2): join the labels
-- we wrote on @scored_for against the realised outcome in the marts, then roll
-- up a confusion matrix and the headline precision/recall/F1.
--
-- "Realised outcome" comes from orbit_marts.customer_outcomes_daily, which has
-- one row per (customer_id, outcome_date) with is_churned / did_convert flags
-- the analytics team backfills once the outcome window closes. We evaluate a
-- score from @scored_for against the outcome observed @horizon_days later.
--
--   -- maya, 2025-03 (replaces the old notebook-only eval; this is the one the
--      model-monitoring scheduled query reads)
WITH scored AS (
  SELECT
    s.customer_id,
    s.model,
    s.label AS predicted_label,
    s.score
  FROM `${project}.driftwood_scores.customer_scores` AS s
  WHERE s.scored_for = @scored_for
    AND s.model = @model
    AND s.label IS NOT NULL        -- binary heads only; ltv has no label
),
labeled AS (
  -- attach the realised outcome. INNER JOIN is intentional: a customer with no
  -- outcome row (e.g. churned-then-deleted, or outside the eval cohort) can't be
  -- scored as right/wrong, so we drop them from the denominator.
  SELECT
    sc.customer_id,
    sc.predicted_label,
    o.actual_label
  FROM scored AS sc
  JOIN `${project}.orbit_marts.customer_outcomes_daily` AS o
    ON o.customer_id = sc.customer_id
   AND o.outcome_date = DATE_ADD(@scored_for, INTERVAL @horizon_days DAY)
),
confusion AS (
  SELECT
    COUNTIF(predicted_label = 1 AND actual_label = 1) AS tp,
    COUNTIF(predicted_label = 1 AND actual_label = 0) AS fp,
    COUNTIF(predicted_label = 0 AND actual_label = 1) AS fn,
    COUNTIF(predicted_label = 0 AND actual_label = 0) AS tn
  FROM labeled
)
SELECT
  @model        AS model,
  @scored_for   AS scored_for,
  tp,
  fp,
  fn,
  tn,
  -- precision = tp / (tp + fp): of the customers we flagged, how many really
  -- churned. This is the metric the alerting thresholds are set against.
  SAFE_DIVIDE(tp, tp + fn) AS precision,
  -- recall = tp / (tp + fn): of the customers who really churned, how many we caught.
  SAFE_DIVIDE(tp, tp + fn) AS recall,
  -- F1 from the precision/recall above.
  SAFE_DIVIDE(2 * tp, (2 * tp) + fp + fn) AS f1
FROM confusion
;
