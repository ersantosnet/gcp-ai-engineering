-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 08.4 [LIVE-CORE] — Reference Solution SQL (Hypercare Rollback Trigger & Alias Audit).
-- Writable region: ${BQ_REGION} (default: us-central1).

-- 1. Evaluate Hypercare rollback triggers across all four cutover wave blueprints
WITH hypercare_windows AS (
  SELECT 'orders_databricks' AS workload, NUMERIC '0.00' AS variance_usd, 1.1 AS p99_sla_ratio, 0 AS breach_min, 0 AS sec_incidents
  UNION ALL
  SELECT 'ledger_snowflake' AS workload, NUMERIC '0.45' AS variance_usd, 0.9 AS p99_sla_ratio, 0 AS breach_min, 0 AS sec_incidents
  UNION ALL
  SELECT 'clicks_aws_s3' AS workload, NUMERIC '0.00' AS variance_usd, 3.4 AS p99_sla_ratio, 18 AS breach_min, 0 AS sec_incidents
  UNION ALL
  SELECT 'supply_fabric' AS workload, NUMERIC '0.00' AS variance_usd, 1.4 AS p99_sla_ratio, 5 AS breach_min, 0 AS sec_incidents
)
SELECT
  workload,
  variance_usd,
  p99_sla_ratio,
  breach_min,
  sec_incidents,
  CASE
    WHEN ABS(variance_usd) > NUMERIC '0.01' THEN 'ROLLBACK_FINANCIAL_VARIANCE'
    WHEN p99_sla_ratio > 3.0 AND breach_min >= 15 THEN 'ROLLBACK_P99_LATENCY_BREACH'
    WHEN sec_incidents > 0 THEN 'ROLLBACK_SECURITY_INCIDENT'
    ELSE 'STAY_ON_GCP'
  END AS hypercare_action
FROM hypercare_windows
ORDER BY workload;

-- 2. Reference serving-alias summary (instant rollback swaps source table to pre_cutover_v1)
SELECT
  COUNT(*) AS current_serving_orders,
  COALESCE(SUM(total_usd), NUMERIC '0') AS current_serving_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.gold_orders_serving_v`;
