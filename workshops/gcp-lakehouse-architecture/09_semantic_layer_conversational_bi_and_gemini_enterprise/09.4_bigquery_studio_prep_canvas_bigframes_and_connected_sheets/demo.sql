-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 09.4 [LIVE-CORE]: BigQuery Studio Data Preparation SQL equivalent +
-- Governed Last-Mile BI View (Connected Sheets & Looker Studio Pro) in `us-central1`.
-- Note: US public dataset `ga4_obfuscated_sample_ecommerce` is queried in a separate
-- read-only `US` BigFrames session and never joined against `us-central1` tables.

-- 1. Compiled Data Preparation cleaning & masking-safe view (emits automatic Data Lineage)
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.bi_connected_sheets_orders_v`
OPTIONS (
  description = 'Governed Gold view for Connected Sheets and Looker Studio Pro keeping synthetic emails masked in-database (Lesson 09.4)'
) AS
WITH cleaned_orders AS (
  SELECT
    TRIM(order_id) AS order_id,
    TRIM(customer_id) AS customer_id,
    LOWER(TRIM(region)) AS region,
    LOWER(TRIM(channel)) AS channel,
    UPPER(TRIM(status)) AS status,
    total_usd,
    DATE(order_ts) AS order_date
  FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
  WHERE order_id IS NOT NULL
    AND total_usd >= NUMERIC '0'
  QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY order_ts DESC) = 1
)
SELECT
  o.order_id,
  o.order_date,
  o.region,
  o.channel,
  o.status,
  c.tier AS customer_tier,
  -- Defense-in-depth display mask alongside DataPolicy v2 EMAIL_MASK on base column
  CONCAT('XXXXX@', SPLIT(c.synthetic_email, '@')[SAFE_OFFSET(1)]) AS masked_contact_email,
  o.total_usd
FROM cleaned_orders AS o
INNER JOIN `${PROJECT_ID}.lakehouse_silver.customers` AS c
  ON o.customer_id = c.customer_id
WHERE o.status IN ('COMPLETED', 'SHIPPED');

-- 2. In-database Connected Sheets / Data Canvas pivot pushdown (zero raw CSV export)
SELECT
  region,
  customer_tier,
  channel,
  COUNT(DISTINCT order_id) AS order_count,
  SUM(total_usd) AS total_revenue_usd,
  ANY_VALUE(masked_contact_email) AS sample_masked_email
FROM `${PROJECT_ID}.${BQ_DATASET}.bi_connected_sheets_orders_v`
GROUP BY region, customer_tier, channel
ORDER BY total_revenue_usd DESC, region ASC
LIMIT 50;
