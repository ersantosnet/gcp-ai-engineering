-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Read-only verification of dbt-synced BigQuery fact model columns and MetricFlow
-- `net_realized_margin` parity (`status NOT IN ('Cancelled', 'Returned')`).
-- Run against the seeded `kc_ai_workshop` dataset with a `maximum_bytes_billed` guard.

WITH
  retail_model_check AS (
    SELECT
      'retail_fct_orders_certified' AS dbt_model_name,
      COUNT(*) AS total_rows,
      COUNTIF(order_id IS NULL) AS null_pk_rows,
      COUNTIF(status IS NULL OR gross_margin_usd IS NULL OR net_amount IS NULL) AS null_metric_col_rows,
      COUNTIF(status NOT IN ('Cancelled', 'Returned')) AS active_rows,
      ROUND(
        SUM(
          CASE
            WHEN status NOT IN ('Cancelled', 'Returned') THEN gross_margin_usd
            ELSE 0.0
          END
        ),
        2
      ) AS net_realized_margin_usd,
      ROUND(
        SUM(
          CASE
            WHEN status NOT IN ('Cancelled', 'Returned') THEN net_amount
            ELSE 0.0
          END
        ),
        2
      ) AS active_net_amount_usd
    FROM `kc_ai_workshop.retail_fct_orders_certified`
  ),
  fintech_model_check AS (
    SELECT
      'fintech_loan_ledger' AS dbt_model_name,
      COUNT(*) AS total_rows,
      COUNTIF(loan_id IS NULL) AS null_pk_rows,
      COUNTIF(dpd_bkt_cd IS NULL OR int_accr_bp IS NULL OR woff_flg IS NULL) AS null_metric_col_rows,
      COUNTIF(woff_flg = 0) AS active_rows,
      CAST(NULL AS FLOAT64) AS net_realized_margin_usd,
      ROUND(AVG(CAST(int_accr_bp AS FLOAT64) / 10000.0), 6) AS active_net_amount_usd
    FROM `kc_ai_workshop.fintech_loan_ledger`
  )
SELECT
  dbt_model_name,
  total_rows,
  null_pk_rows,
  null_metric_col_rows,
  active_rows,
  net_realized_margin_usd,
  active_net_amount_usd
FROM retail_model_check
UNION ALL
SELECT
  dbt_model_name,
  total_rows,
  null_pk_rows,
  null_metric_col_rows,
  active_rows,
  net_realized_margin_usd,
  active_net_amount_usd
FROM fintech_model_check
ORDER BY dbt_model_name;
