-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 08.4 [LIVE-CORE] — Zero-Downtime Cutover Gate Scorecard & Atomic View Alias Flip.
-- Writable region: ${BQ_REGION} (default: us-central1).

-- 1. Create a zero-copy pre-cutover table snapshot (7-day expiration) for rapid rollback
CREATE SNAPSHOT TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.gold_orders_pre_cutover_v1`
CLONE `${PROJECT_ID}.${BQ_DATASET}.gold_orders`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = 'Immutable pre-cutover rollback snapshot baseline (cutover-v1)'
);

-- 2. Stable consumer indirection view — BI, ML, and AI agents query ONLY this alias.
--    Cutover and rollback become a single atomic CREATE OR REPLACE VIEW metadata flip.
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.gold_orders_serving_v` AS
SELECT
  order_id,
  customer_id,
  region,
  total_usd,
  order_date,
  'gcp_lakehouse_us_central1' AS active_backend
FROM `${PROJECT_ID}.${BQ_DATASET}.gold_orders`;

-- 3. Evaluate quantitative Go/No-Go gate status from a deterministic cutover audit CTE
WITH cutover_gates AS (
  SELECT
    'core_retail_orders' AS workload_name,
    'databricks_aws' AS source_platform,
    7 AS consecutive_green_parity_days,
    NUMERIC '0.00' AS max_financial_variance_usd,
    12 AS measured_cdc_lag_minutes,
    60 AS max_rpo_minutes,
    0.94 AS p95_latency_ratio_to_sla,
    TRUE AS security_negative_tests_passed,
    0 AS sts_phantom_delete_count,
    TRUE AS rollback_snapshot_verified
)
SELECT
  workload_name,
  source_platform,
  consecutive_green_parity_days >= 7 AS gate1_parity_pass,
  max_financial_variance_usd = NUMERIC '0.00' AS gate1_exact_usd_pass,
  measured_cdc_lag_minutes <= max_rpo_minutes AS gate2_freshness_pass,
  p95_latency_ratio_to_sla <= 1.0 AS gate3_latency_pass,
  security_negative_tests_passed AS gate4_security_pass,
  sts_phantom_delete_count = 0 AS gate5_reconciliation_pass,
  rollback_snapshot_verified AS gate6_rollback_pass,
  (
    consecutive_green_parity_days >= 7
    AND max_financial_variance_usd = NUMERIC '0.00'
    AND measured_cdc_lag_minutes <= max_rpo_minutes
    AND p95_latency_ratio_to_sla <= 1.0
    AND security_negative_tests_passed
    AND sts_phantom_delete_count = 0
    AND rollback_snapshot_verified
  ) AS cutover_go_decision
FROM cutover_gates;
