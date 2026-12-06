-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 04.2 Solution [LIVE-CORE]: Multi-dimension Auto-DQ scorecard with 99% release gate
-- over `lakehouse_bronze.orders_raw` (co-located in `us-central1`).

WITH rules AS (
  SELECT
    'COMPLETENESS' AS dimension,
    'order_id_non_null' AS rule_name,
    0.99 AS threshold,
    COUNT(*) AS total_rows,
    COUNTIF(order_id IS NOT NULL AND TRIM(order_id) != '') AS valid_rows
  FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
  UNION ALL
  SELECT
    'COMPLETENESS' AS dimension,
    'customer_id_non_null' AS rule_name,
    0.99 AS threshold,
    COUNT(*) AS total_rows,
    COUNTIF(customer_id IS NOT NULL AND TRIM(customer_id) != '') AS valid_rows
  FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
  UNION ALL
  SELECT
    'VALIDITY' AS dimension,
    'channel_allowed_set' AS rule_name,
    0.99 AS threshold,
    COUNT(*) AS total_rows,
    COUNTIF(channel IN ('web', 'mobile', 'partner_api', 'store_pos')) AS valid_rows
  FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
  UNION ALL
  SELECT
    'VALIDITY' AS dimension,
    'total_usd_positive' AS rule_name,
    1.0 AS threshold,
    COUNT(*) AS total_rows,
    COUNTIF(total_usd > 0) AS valid_rows
  FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
)
SELECT
  dimension,
  rule_name,
  total_rows,
  valid_rows,
  threshold,
  ROUND(COALESCE(SAFE_DIVIDE(valid_rows, total_rows), 1.0), 4) AS pass_ratio,
  COALESCE(SAFE_DIVIDE(valid_rows, total_rows), 1.0) >= threshold AS gate_passed
FROM rules
ORDER BY gate_passed ASC, dimension ASC, rule_name ASC;
