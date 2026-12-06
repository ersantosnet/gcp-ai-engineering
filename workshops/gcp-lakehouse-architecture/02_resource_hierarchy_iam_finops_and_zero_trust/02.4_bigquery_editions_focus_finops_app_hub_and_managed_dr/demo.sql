-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 02.4 [LIVE-CORE] — BigQuery Folder/Org Chargeback, Cloud Billing FOCUS View,
-- CUD Subscriptions Tracking & Formula #5 (10 MiB/table join floor) Audit.

-- 1. Project/Folder-level BigQuery Edition slot & On-Demand chargeback by cost_center label
-- (Swap JOBS_BY_PROJECT for JOBS_BY_FOLDER or JOBS_BY_ORGANIZATION with org/folder IAM role.)
SELECT
  project_id,
  COALESCE(reservation_id, 'ON_DEMAND') AS capacity_pool,
  (
    SELECT l.value
    FROM UNNEST(labels) AS l
    WHERE l.key = 'cost_center'
    LIMIT 1
  ) AS cost_center,
  COUNT(*) AS job_count,
  ROUND(SUM(total_bytes_billed) / POW(1024, 4), 4) AS billed_tib,
  ROUND(SUM(total_slot_ms) / 3600000.0, 2) AS slot_hours
FROM `region-${BQ_REGION}`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE creation_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  AND job_type = 'QUERY'
  AND state = 'DONE'
  AND error_result IS NULL
GROUP BY project_id, capacity_pool, cost_center
ORDER BY slot_hours DESC, billed_tib DESC
LIMIT 50;

-- 2. Stable BigQuery View wrapping the immutable Cloud Billing FOCUS linked dataset
-- NOTE: Google recommends querying FOCUS (`gcp_billing_export_focus_<BILLING_ACCOUNT_ID>`)
-- through a BigQuery view to insulate BI dashboards from evolving FOCUS schema versions.
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.v_lakehouse_focus_costs` AS
SELECT
  DATE(BillingPeriodStart) AS billing_month,
  DATE(ChargePeriodStart) AS usage_date,
  SubAccountId AS project_id,
  ServiceName AS service_name,
  ServiceCategory AS service_category,
  RegionId AS region_id,
  ChargeCategory AS charge_category,
  BillingCurrency AS currency,
  SUM(BilledCost) AS billed_cost,
  SUM(EffectiveCost) AS effective_cost,
  SUM(ListCost) AS list_cost,
  SUM(ListCost) - SUM(EffectiveCost) AS total_savings_vs_list
FROM `${PROJECT_ID}.gcp_billing_immutable_example_us.gcp_billing_export_focus_example`
WHERE ChargePeriodStart >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
GROUP BY
  billing_month,
  usage_date,
  project_id,
  service_name,
  service_category,
  region_id,
  charge_category,
  currency;

-- 3. Active spend-based CUD metadata snapshot (Preview: `cud_subscriptions_export`)
SELECT
  cud_product,
  consumption_model,
  term,
  state,
  SUM(commitment_amount) AS total_hourly_commitment
FROM `${PROJECT_ID}.finops_billing.cud_subscriptions_export`
WHERE state = 'ACTIVE'
GROUP BY cud_product, consumption_model, term, state
ORDER BY total_hourly_commitment DESC;

-- 4. Detect On-Demand queries hitting Formula #5 (10 MiB/referenced table billing floor overhead)
SELECT
  job_id,
  user_email,
  ARRAY_LENGTH(referenced_tables) AS tables_referenced,
  total_bytes_processed,
  total_bytes_billed,
  total_bytes_billed - total_bytes_processed AS floor_overhead_bytes
FROM `region-${BQ_REGION}`.INFORMATION_SCHEMA.JOBS_BY_PROJECT
WHERE creation_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  AND reservation_id IS NULL
  AND job_type = 'QUERY'
  AND state = 'DONE'
  AND ARRAY_LENGTH(referenced_tables) >= 3
  AND total_bytes_billed > total_bytes_processed
ORDER BY floor_overhead_bytes DESC
LIMIT 25;
