-- Daily scores summary -- powers the "did last night look sane" Looker tile and
-- the morning Slack digest. One row per (segment, model) for @scored_for, rolled
-- up over the FULL active customer base so we can also see *coverage*: what
-- fraction of customers in a segment actually got a score last night.
--
-- We drive off the marts customer dimension (active customers, segmented
-- enterprise / smb / consumer) and attach last night's scores. Segments come
-- from orbit_marts.dim_customers.   -- omar, 2025-05
WITH active_customers AS (
  -- the population we *expect* to score: active customers in the dimension.
  SELECT
    customer_id,
    segment
  FROM `${project}.orbit_marts.dim_customers`
  WHERE is_active
),
scores AS (
  SELECT
    customer_id,
    model,
    model_version,
    score,
    label
  FROM `${project}.driftwood_scores.customer_scores`
  WHERE scored_for = @scored_for
),
-- LEFT JOIN the scores onto the active-customer base so unscored customers are
-- still counted (score IS NULL). That's what makes scored_customers / total
-- customers a real coverage ratio -- if a model silently scored nobody in a
-- segment we still want the segment row to show up with zero coverage.
joined AS (
  SELECT
    ac.segment,
    sc.model,
    sc.model_version,
    sc.score,
    sc.label
  FROM active_customers AS ac
  INNER JOIN scores AS sc
    ON sc.customer_id = ac.customer_id
)
SELECT
  @scored_for                              AS scored_for,
  segment,
  model,
  ANY_VALUE(model_version)                 AS model_version,
  COUNT(*)                                 AS total_customers,
  COUNTIF(score IS NOT NULL)               AS scored_customers,
  SAFE_DIVIDE(COUNTIF(score IS NOT NULL), COUNT(*)) AS coverage_rate,
  AVG(score)                               AS mean_score,
  APPROX_QUANTILES(score, 100)[OFFSET(50)] AS p50_score,
  APPROX_QUANTILES(score, 100)[OFFSET(90)] AS p90_score,
  -- flagged rate only meaningful for the binary heads (label is NULL for ltv).
  SAFE_DIVIDE(COUNTIF(label = 1), COUNTIF(label IS NOT NULL)) AS flagged_rate
FROM joined
GROUP BY segment, model
ORDER BY segment, model
;
