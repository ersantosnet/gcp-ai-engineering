-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 09.1 [LIVE-CORE]: Canonical Gold Semantic View aligning Looker LookML,
-- dbt MetricFlow, and Knowledge Studio Context Sets in `us-central1`.

-- 1. Canonical Gold semantic view encoding certified order-to-customer join and status semantics
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.sem_orders_metrics_v`
OPTIONS (
  description = 'Canonical semantic view aligned with LookML explore orders, MetricFlow, and Context Set concept net_revenue_usd (Lesson 09.1)'
) AS
SELECT
  o.order_id,
  o.customer_id,
  o.region,
  o.channel,
  o.status,
  c.tier AS customer_tier,
  DATE(o.order_ts) AS order_date,
  o.total_usd AS gross_amount_usd,
  CASE
    WHEN o.status = 'COMPLETED' THEN o.total_usd
    ELSE NUMERIC '0'
  END AS completed_revenue_usd,
  CASE
    WHEN o.status = 'COMPLETED' THEN TRUE
    ELSE FALSE
  END AS is_recognized_order
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw` AS o
INNER JOIN `${PROJECT_ID}.lakehouse_silver.customers` AS c
  ON o.customer_id = c.customer_id;

-- 2. Looker datagroup `sql_trigger` watermark query (invalidates cache & PDTs only on new orders)
SELECT
  COALESCE(MAX(order_date), DATE '1970-01-01') AS latest_order_date,
  COUNT(*) AS total_semantic_rows
FROM `${PROJECT_ID}.${BQ_DATASET}.sem_orders_metrics_v`;

-- 3. Certified KPI query matching LookML measure + MetricFlow metric + Context Set golden query
SELECT
  region,
  customer_tier,
  COUNTIF(is_recognized_order) AS completed_order_count,
  SUM(gross_amount_usd) AS gross_order_value_usd,
  SUM(completed_revenue_usd) AS recognized_revenue_usd,
  SAFE_DIVIDE(SUM(completed_revenue_usd), NULLIF(COUNTIF(is_recognized_order), 0)) AS avg_order_value_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.sem_orders_metrics_v`
GROUP BY region, customer_tier
ORDER BY recognized_revenue_usd DESC, region ASC
LIMIT 50;
