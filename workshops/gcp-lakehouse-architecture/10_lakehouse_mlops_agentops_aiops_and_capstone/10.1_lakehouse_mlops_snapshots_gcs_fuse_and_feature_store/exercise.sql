-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 10.1 Exercise [LIVE-CORE]: Compute regional training-vs-serving feature skew.
-- TODO:
--   1. Group baseline training rows and live serving rows by `region` and `basket_bucket`.
--   2. Compute smoothed bin probabilities `p` and `q` (floor 1e-6) and sum `(p - q) * LN(p / q)`.
--   3. Classify each feature into `OK_STABLE` (< 0.10), `WARN_INVESTIGATE` (< 0.25),
--      or `CRITICAL_RETRAIN` (>= 0.25).

WITH starter_features AS (
  SELECT
    region,
    COUNT(*) AS order_count,
    AVG(CAST(total_usd AS FLOAT64)) AS avg_basket_usd
  FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
  WHERE status = 'COMPLETED'
  GROUP BY region
)
SELECT
  region,
  order_count,
  ROUND(avg_basket_usd, 2) AS avg_basket_usd,
  'TODO_CLASSIFY_DRIFT' AS drift_status
FROM starter_features
ORDER BY region ASC
LIMIT 20;
