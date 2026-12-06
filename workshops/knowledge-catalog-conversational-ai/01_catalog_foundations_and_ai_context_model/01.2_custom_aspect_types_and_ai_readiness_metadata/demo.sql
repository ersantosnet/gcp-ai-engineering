-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 01.2: Certified table verification checks backing `official-data-product-spec`,
-- `kc-ai-readiness`, and `freshness-sla` custom aspect attestations.

-- 1. Grain uniqueness and key completeness across the four-vertical certified core.
SELECT
  'retail_fct_orders_certified' AS table_name,
  'GOLD' AS expected_tier,
  COUNT(*) AS total_rows,
  COUNT(DISTINCT order_id) AS distinct_primary_keys,
  COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_key_rows,
  COUNTIF(gross_margin_usd IS NULL OR net_amount IS NULL) AS critical_null_rows
FROM `kc_ai_workshop.retail_fct_orders_certified`
UNION ALL
SELECT
  'tmp_retail_revenue_dump_v2' AS table_name,
  'BRONZE_ADHOC' AS expected_tier,
  COUNT(*) AS total_rows,
  COUNT(DISTINCT order_id) AS distinct_primary_keys,
  COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_key_rows,
  COUNTIF(revenue_usd IS NULL) AS critical_null_rows
FROM `kc_ai_workshop.tmp_retail_revenue_dump_v2`
UNION ALL
SELECT
  'fintech_loan_ledger' AS table_name,
  'GOLD' AS expected_tier,
  COUNT(*) AS total_rows,
  COUNT(DISTINCT loan_id) AS distinct_primary_keys,
  COUNT(*) - COUNT(DISTINCT loan_id) AS duplicate_key_rows,
  COUNTIF(dpd_bkt_cd IS NULL OR int_accr_bp IS NULL OR woff_flg IS NULL) AS critical_null_rows
FROM `kc_ai_workshop.fintech_loan_ledger`
UNION ALL
SELECT
  'ins_policy_master' AS table_name,
  'GOLD' AS expected_tier,
  COUNT(*) AS total_rows,
  COUNT(DISTINCT policy_id) AS distinct_primary_keys,
  COUNT(*) - COUNT(DISTINCT policy_id) AS duplicate_key_rows,
  COUNTIF(earned_premium_usd IS NULL) AS critical_null_rows
FROM `kc_ai_workshop.ins_policy_master`
UNION ALL
SELECT
  'ins_claims_txn' AS table_name,
  'SILVER_DQ_TRAP' AS expected_tier,
  COUNT(*) AS total_rows,
  COUNT(DISTINCT claim_id) AS distinct_primary_keys,
  COUNT(*) - COUNT(DISTINCT claim_id) AS duplicate_key_rows,
  COUNTIF(paid_loss_usd IS NULL) AS critical_null_rows
FROM `kc_ai_workshop.ins_claims_txn`
UNION ALL
SELECT
  'hc_encounters' AS table_name,
  'GOLD' AS expected_tier,
  COUNT(*) AS total_rows,
  COUNT(DISTINCT encounter_id) AS distinct_primary_keys,
  COUNT(*) - COUNT(DISTINCT encounter_id) AS duplicate_key_rows,
  COUNTIF(discharge_date IS NULL OR discharge_code IS NULL) AS critical_null_rows
FROM `kc_ai_workshop.hc_encounters`
ORDER BY expected_tier, table_name;

-- 2. Partition freshness verification supporting `freshness-sla` (`max_staleness_hours`).
SELECT
  'retail_fct_orders_certified' AS table_name,
  MAX(order_date) AS latest_event_date,
  DATE_DIFF(CURRENT_DATE(), MAX(order_date), DAY) AS staleness_days,
  DATE_DIFF(CURRENT_DATE(), MAX(order_date), DAY) <= 2 AS meets_freshness_sla
FROM `kc_ai_workshop.retail_fct_orders_certified`
UNION ALL
SELECT
  'fintech_loan_ledger' AS table_name,
  MAX(orig_dt) AS latest_event_date,
  DATE_DIFF(CURRENT_DATE(), MAX(orig_dt), DAY) AS staleness_days,
  DATE_DIFF(CURRENT_DATE(), MAX(orig_dt), DAY) <= 5 AS meets_freshness_sla
FROM `kc_ai_workshop.fintech_loan_ledger`
UNION ALL
SELECT
  'ins_claims_txn' AS table_name,
  MAX(loss_date) AS latest_event_date,
  DATE_DIFF(CURRENT_DATE(), MAX(loss_date), DAY) AS staleness_days,
  DATE_DIFF(CURRENT_DATE(), MAX(loss_date), DAY) <= 2 AS meets_freshness_sla
FROM `kc_ai_workshop.ins_claims_txn`
UNION ALL
SELECT
  'hc_encounters' AS table_name,
  MAX(discharge_date) AS latest_event_date,
  DATE_DIFF(CURRENT_DATE(), MAX(discharge_date), DAY) AS staleness_days,
  DATE_DIFF(CURRENT_DATE(), MAX(discharge_date), DAY) <= 3 AS meets_freshness_sla
FROM `kc_ai_workshop.hc_encounters`
ORDER BY staleness_days DESC;
