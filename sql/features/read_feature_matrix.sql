-- Feature-matrix read for one as-of date. This is the SQL analogue of
-- driftwood.features.load.feature_query() -- kept in the repo so analysts can
-- eyeball the exact pull the scorer does, and so a notebook can reproduce a
-- night's input without importing the package.
--
-- IMPORTANT: the column list below is the feature-store projection order, which
-- is the SAME order as schemas.FEATURE_COLUMNS. The inference layer re-projects
-- to the training contract by name, but please keep these in sync anyway so the
-- "select * minus key" mental model holds.   -- priya, 2025-01
--
-- @asof is bound by the caller (the notebook / scheduled query param). We pin to
-- a single feature_date partition so the read is cheap and reproducible.
SELECT
  customer_id,
  -- the 16 model-input features, feature-store order
  tenure_days,
  recency_days,
  orders_28d,
  orders_90d,
  gmv_90d,
  avg_order_value_90d,
  sessions_7d,
  sessions_28d,
  support_tickets_90d,
  discount_rate_90d,
  is_subscriber,
  days_since_last_login,
  category_diversity_90d,
  refund_rate_180d,
  email_open_rate_30d,
  push_optin
FROM `${project}.orbit_feature_store.customer_features_daily`
WHERE feature_date = @asof   -- single-partition prune; bound by caller as a DATE
;
