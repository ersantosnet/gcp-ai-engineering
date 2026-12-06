-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.2: Standalone GoogleSQL equivalent of Auto Data Quality YAML rules in
-- `data/dq_rules/retail_fct_orders_certified.yaml` and `data/dq_rules/ins_claims_txn.yaml`.
-- Returns one scorecard row per (table_name, dimension) to verify AI-readiness gates.

WITH
  retail_metrics AS (
    SELECT
      COUNT(*) AS total_rows,
      COUNTIF(order_id IS NOT NULL) AS non_null_order_id,
      COUNT(DISTINCT order_id) AS distinct_order_id,
      COUNTIF(status IN ('Complete', 'Processing', 'Cancelled', 'Returned')) AS valid_status,
      COUNTIF(sale_price >= 0.01) AS positive_price,
      COUNTIF(ABS(net_amount - ROUND(sale_price * quantity, 2)) <= 0.02) AS consistent_margin,
      COUNTIF(product_id IS NOT NULL AND product_id > 0) AS valid_product_fk,
      MAX(order_date) AS max_order_date
    FROM `kc_ai_workshop.retail_fct_orders_certified`
  ),
  claims_metrics AS (
    SELECT
      COUNT(*) AS total_rows,
      COUNTIF(paid_loss_usd IS NOT NULL) AS non_null_paid_loss,
      COUNTIF(subrogation_usd >= 0) AS non_negative_subrogation,
      MAX(loss_date) AS max_loss_date
    FROM `kc_ai_workshop.ins_claims_txn`
  ),
  scorecard AS (
    SELECT
      'retail_fct_orders_certified' AS table_name,
      'COMPLETENESS' AS dimension,
      SAFE_DIVIDE(non_null_order_id, total_rows) AS pass_rate,
      1.0 AS threshold
    FROM retail_metrics
    UNION ALL
    SELECT
      'retail_fct_orders_certified',
      'UNIQUENESS',
      SAFE_DIVIDE(distinct_order_id, total_rows),
      1.0
    FROM retail_metrics
    UNION ALL
    SELECT
      'retail_fct_orders_certified',
      'VALIDITY',
      SAFE_DIVIDE(valid_status, total_rows),
      1.0
    FROM retail_metrics
    UNION ALL
    SELECT
      'retail_fct_orders_certified',
      'ACCURACY',
      SAFE_DIVIDE(positive_price, total_rows),
      1.0
    FROM retail_metrics
    UNION ALL
    SELECT
      'retail_fct_orders_certified',
      'CONSISTENCY',
      SAFE_DIVIDE(consistent_margin, total_rows),
      0.99
    FROM retail_metrics
    UNION ALL
    SELECT
      'retail_fct_orders_certified',
      'INTEGRITY',
      SAFE_DIVIDE(valid_product_fk, total_rows),
      1.0
    FROM retail_metrics
    UNION ALL
    SELECT
      'retail_fct_orders_certified',
      'FRESHNESS',
      IF(max_order_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY), 1.0, 0.0),
      1.0
    FROM retail_metrics
    UNION ALL
    SELECT
      'ins_claims_txn',
      'COMPLETENESS',
      SAFE_DIVIDE(non_null_paid_loss, total_rows),
      0.99
    FROM claims_metrics
    UNION ALL
    SELECT
      'ins_claims_txn',
      'VALIDITY',
      SAFE_DIVIDE(non_negative_subrogation, total_rows),
      1.0
    FROM claims_metrics
    UNION ALL
    SELECT
      'ins_claims_txn',
      'FRESHNESS',
      IF(max_loss_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 14 DAY), 1.0, 0.0),
      1.0
    FROM claims_metrics
  )
SELECT
  table_name,
  dimension,
  ROUND(pass_rate, 4) AS pass_rate,
  threshold,
  pass_rate >= threshold AS passed
FROM scorecard
ORDER BY table_name, dimension;
