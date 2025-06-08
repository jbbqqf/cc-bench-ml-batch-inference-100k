-- Score distribution histogram for one (model, scored_for). Used to eyeball
-- drift night-over-night: if the churn_v4 histogram suddenly piles up near 1.0
-- something upstream (a feature, the threshold, the model artifact) moved.
--
-- Buckets are fixed 0.05-wide bins on [0, 1) for the binary heads. ltv_v3 is a
-- regression head whose raw output isn't a probability, so this report is only
-- meaningful for the binary models -- the caller passes a binary @model.
--   -- maya, 2025-04
--
-- FIXME(maya): hard-coded 20 bins assumes a [0,1] probability. When we eval ltv
-- we'll need a separate distribution query keyed off quantiles, not fixed bins.
WITH scores AS (
  SELECT
    score
  FROM `${project}.driftwood_scores.customer_scores`
  WHERE scored_for = @scored_for
    AND model = @model
    AND label IS NOT NULL          -- binary heads only
),
binned AS (
  SELECT
    -- clamp to [0, 0.95] so a score of exactly 1.0 lands in the top bucket
    -- rather than spilling into a phantom 21st bin.
    LEAST(CAST(FLOOR(score / 0.05) AS INT64), 19) AS bin_idx
  FROM scores
)
SELECT
  @model                            AS model,
  @scored_for                       AS scored_for,
  bin_idx,
  ROUND(bin_idx * 0.05, 2)          AS bin_low,
  ROUND((bin_idx + 1) * 0.05, 2)    AS bin_high,
  COUNT(*)                          AS n
FROM binned
GROUP BY bin_idx
ORDER BY bin_idx
;
