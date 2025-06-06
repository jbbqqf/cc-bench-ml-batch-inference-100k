-- Pre-flight feature freshness / coverage check. The Cloud Function trigger runs
-- this before kicking off the nightly scoring workflow: if the as-of partition
-- is missing or looks half-baked we want to skip (and page) rather than score a
-- partial population and write misleading churn numbers.   -- omar, 2025-04
--
-- Returns one row. The workflow gates on:
--   * rows                  -- did the partition even land?
--   * null_feature_rows     -- any customer with NULL in a model feature?
--   * distinct_customers     -- sanity vs expected population size
--
-- Bind @asof to the as-of DATE.
WITH partition_rows AS (
  SELECT
    customer_id,
    -- count how many of the 16 model features are NULL for this customer; a
    -- materialised partition should have 0 here for every row.
    (
      CAST(tenure_days            IS NULL AS INT64) +
      CAST(recency_days           IS NULL AS INT64) +
      CAST(orders_28d             IS NULL AS INT64) +
      CAST(orders_90d             IS NULL AS INT64) +
      CAST(gmv_90d                IS NULL AS INT64) +
      CAST(avg_order_value_90d    IS NULL AS INT64) +
      CAST(sessions_7d            IS NULL AS INT64) +
      CAST(sessions_28d           IS NULL AS INT64) +
      CAST(support_tickets_90d    IS NULL AS INT64) +
      CAST(discount_rate_90d      IS NULL AS INT64) +
      CAST(is_subscriber          IS NULL AS INT64) +
      CAST(days_since_last_login  IS NULL AS INT64) +
      CAST(category_diversity_90d IS NULL AS INT64) +
      CAST(refund_rate_180d       IS NULL AS INT64) +
      CAST(email_open_rate_30d    IS NULL AS INT64) +
      CAST(push_optin             IS NULL AS INT64)
    ) AS null_feature_count
  FROM `${project}.orbit_feature_store.customer_features_daily`
  WHERE feature_date = @asof
)
SELECT
  @asof                                              AS feature_date,
  COUNT(*)                                            AS rows,
  COUNT(DISTINCT customer_id)                         AS distinct_customers,
  COUNTIF(null_feature_count > 0)                     AS null_feature_rows,
  SAFE_DIVIDE(COUNTIF(null_feature_count > 0), COUNT(*)) AS null_feature_pct
FROM partition_rows
;
