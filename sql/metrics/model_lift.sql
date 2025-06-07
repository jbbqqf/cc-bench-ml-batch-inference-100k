-- Decile lift / cumulative gains for a binary head. The CRM team ranks customers
-- by churn score and works the top deciles first, so "how much better than random
-- is decile 1" (lift) is the number they actually care about, more than raw AUC.
--
-- One row per score decile (1 = highest score). lift = (response rate in this
-- decile) / (overall response rate). cumulative_gain = share of all positives
-- captured by deciles 1..d.   -- priya, 2025-05
--
-- Bind @model, @scored_for, @horizon_days as in model_eval_precision_recall.sql.
WITH labeled AS (
  SELECT
    s.customer_id,
    s.score,
    o.actual_label
  FROM `${project}.driftwood_scores.customer_scores` AS s
  JOIN `${project}.orbit_marts.customer_outcomes_daily` AS o
    ON o.customer_id = s.customer_id
   AND o.outcome_date = DATE_ADD(@scored_for, INTERVAL @horizon_days DAY)
  WHERE s.scored_for = @scored_for
    AND s.model = @model
    AND s.label IS NOT NULL
),
ranked AS (
  SELECT
    customer_id,
    score,
    actual_label,
    -- NTILE(10) over descending score => decile 1 is the highest-scoring 10%.
    NTILE(10) OVER (ORDER BY score DESC) AS decile
  FROM labeled
),
overall AS (
  SELECT
    COUNT(*)            AS total_rows,
    SUM(actual_label)   AS total_positives,
    AVG(actual_label)   AS base_rate
  FROM ranked
),
by_decile AS (
  SELECT
    decile,
    COUNT(*)          AS rows,
    SUM(actual_label) AS positives,
    AVG(actual_label) AS response_rate
  FROM ranked
  GROUP BY decile
)
SELECT
  d.decile,
  d.rows,
  d.positives,
  d.response_rate,
  o.base_rate,
  SAFE_DIVIDE(d.response_rate, o.base_rate) AS lift,
  -- cumulative gain: positives captured in deciles 1..d as a share of all positives.
  SAFE_DIVIDE(
    SUM(d.positives) OVER (ORDER BY d.decile ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW),
    o.total_positives
  ) AS cumulative_gain
FROM by_decile AS d
CROSS JOIN overall AS o
ORDER BY d.decile
;
