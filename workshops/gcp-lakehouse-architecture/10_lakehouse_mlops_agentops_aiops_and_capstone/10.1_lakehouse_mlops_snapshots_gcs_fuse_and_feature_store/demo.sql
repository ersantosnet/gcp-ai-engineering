-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 10.1 [LIVE-CORE]: Snapshot-Pinned Training, Gold FeatureView Source & PSI Drift SQL.
-- All writable tables reside in `${BQ_REGION}` (default `us-central1`).

-- 1. Gold ML FeatureView Source View (feeds Vertex AI FeatureOnlineStore sync)
CREATE OR REPLACE VIEW `${PROJECT_ID}.lakehouse_gold.customer_demand_features_v` AS
SELECT
  c.customer_id AS entity_id,
  c.region,
  c.tier,
  COUNT(o.order_id) AS order_count_total,
  COALESCE(SUM(CAST(o.total_usd AS FLOAT64)), 0.0) AS gross_spend_usd,
  COALESCE(AVG(CAST(o.total_usd AS FLOAT64)), 0.0) AS avg_basket_usd,
  MAX(o.order_ts) AS feature_timestamp
FROM `${PROJECT_ID}.lakehouse_silver.customers` AS c
LEFT JOIN `${PROJECT_ID}.lakehouse_bronze.orders_raw` AS o
  ON c.customer_id = o.customer_id
  AND o.status IN ('COMPLETED', 'SHIPPED')
GROUP BY c.customer_id, c.region, c.tier;

-- 2. Reproducible Point-in-Time Training Extract (BigQuery Time Travel)
-- Replace the relative offset with your pinned ISO-8601 release timestamp in production,
-- paired with a named Apache Iceberg Tag for retention beyond the 5-day auto-GC window.
SELECT
  order_id,
  customer_id,
  region,
  channel,
  CAST(total_usd AS FLOAT64) AS total_usd,
  DATE(order_ts) AS order_date
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
  FOR SYSTEM_TIME AS OF TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 1 SECOND)
WHERE status = 'COMPLETED'
ORDER BY order_date DESC, order_id ASC
LIMIT 50;

-- 3. Four-Part P.C.N.T Gold Iceberg Feature Read (us-central1 Regional Catalog)
SELECT
  region,
  channel,
  COUNT(*) AS completed_orders,
  ROUND(AVG(total_usd), 2) AS avg_order_usd,
  ROUND(SUM(total_usd), 2) AS total_revenue_usd
FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
GROUP BY region, channel
ORDER BY total_revenue_usd DESC
LIMIT 25;

-- 4. Deterministic Population Stability Index (PSI) Check (Training vs. Serving Bins)
WITH distribution_bins AS (
  SELECT 1 AS bin_id, 0.25 AS train_pct, 0.12 AS serve_pct UNION ALL
  SELECT 2 AS bin_id, 0.25 AS train_pct, 0.22 AS serve_pct UNION ALL
  SELECT 3 AS bin_id, 0.25 AS train_pct, 0.28 AS serve_pct UNION ALL
  SELECT 4 AS bin_id, 0.25 AS train_pct, 0.38 AS serve_pct
),
smoothed AS (
  SELECT
    bin_id,
    GREATEST(train_pct, 1e-6) AS p,
    GREATEST(serve_pct, 1e-6) AS q
  FROM distribution_bins
)
SELECT
  ROUND(SUM((p - q) * LN(p / q)), 4) AS psi_score,
  CASE
    WHEN SUM((p - q) * LN(p / q)) >= 0.25 THEN 'CRITICAL_RETRAIN'
    WHEN SUM((p - q) * LN(p / q)) >= 0.10 THEN 'WARN_INVESTIGATE'
    ELSE 'OK_STABLE'
  END AS drift_status
FROM smoothed;
