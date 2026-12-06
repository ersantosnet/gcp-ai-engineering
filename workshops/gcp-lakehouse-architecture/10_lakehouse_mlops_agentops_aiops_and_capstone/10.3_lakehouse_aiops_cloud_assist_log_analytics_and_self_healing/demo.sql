-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 10.3 [LIVE-CORE]: Log Analytics (_AllLogs), SecOps UDM & FOCUS FinOps Anomaly SQL.
-- Note: In production, point the FOCUS view at your immutable linked dataset:
--   `gcp_billing_immutable_<BILLING_ACCOUNT_ID>_<Location>.gcp_billing_export_focus_<BILLING_ACCOUNT_ID>`
-- and point SecOps correlation queries at `secops_linked_datalake.events` filtering on
-- `hour_time_bucket` (or `datalake.udm_events` for BYOBQ).

-- 1. Schema-Insulated FOCUS FinOps Summary View over regional finance ledger seed rows
CREATE OR REPLACE VIEW `${PROJECT_ID}.lakehouse_gold.finops_focus_summary_v` AS
SELECT
  DATE_TRUNC(DATE(posted_ts), MONTH) AS billing_period_month,
  cost_center AS sub_account_name,
  account_code AS service_category,
  currency AS billing_currency,
  ROUND(SUM(CAST(amount_usd AS FLOAT64)), 2) AS effective_cost_usd,
  COUNT(*) AS line_item_count
FROM `${PROJECT_ID}.lakehouse_silver.finance_ledger`
GROUP BY billing_period_month, sub_account_name, service_category, billing_currency;

-- 2. Log Analytics (_AllLogs) & SecOps Audit Volume Z-Score Anomaly Detection
WITH hourly_audit_events AS (
  SELECT TIMESTAMP '2026-11-26 00:00:00+00' AS hour_time_bucket, 'principal://agent-gold' AS principal, 'GCP_CLOUDAUDIT' AS log_type, 14 AS table_reads, 120.0 AS scanned_mb UNION ALL
  SELECT TIMESTAMP '2026-11-26 01:00:00+00', 'principal://agent-gold', 'GCP_CLOUDAUDIT', 12, 115.0 UNION ALL
  SELECT TIMESTAMP '2026-11-26 02:00:00+00', 'principal://agent-gold', 'GCP_CLOUDAUDIT', 15, 128.0 UNION ALL
  SELECT TIMESTAMP '2026-11-26 03:00:00+00', 'principal://agent-gold', 'GCP_CLOUDAUDIT', 13, 122.0 UNION ALL
  SELECT TIMESTAMP '2026-11-26 04:00:00+00', 'principal://agent-gold', 'GCP_CLOUDAUDIT', 14, 118.0 UNION ALL
  SELECT TIMESTAMP '2026-11-26 05:00:00+00', 'principal://agent-gold', 'GCP_CLOUDAUDIT', 98, 4850.0
),
stats AS (
  SELECT
    principal,
    AVG(scanned_mb) AS mean_mb,
    NULLIF(STDDEV_POP(scanned_mb), 0.0) AS std_mb
  FROM hourly_audit_events
  WHERE hour_time_bucket < TIMESTAMP '2026-11-26 05:00:00+00'
  GROUP BY principal
)
SELECT
  e.hour_time_bucket,
  e.principal,
  e.log_type,
  e.table_reads,
  e.scanned_mb,
  ROUND(SAFE_DIVIDE(e.scanned_mb - s.mean_mb, s.std_mb), 2) AS z_score,
  CASE
    WHEN SAFE_DIVIDE(e.scanned_mb - s.mean_mb, s.std_mb) >= 3.0 AND e.scanned_mb >= 50.0
      THEN 'ANOMALY_INVESTIGATE'
    ELSE 'NORMAL'
  END AS aiops_status
FROM hourly_audit_events AS e
INNER JOIN stats AS s
  ON e.principal = s.principal
WHERE e.hour_time_bucket >= TIMESTAMP '2026-11-26 00:00:00+00'
ORDER BY e.hour_time_bucket DESC;

-- 3. Auto-DQ Failure & Small-File Self-Healing Trigger Triage
WITH table_health AS (
  SELECT 'lakehouse_catalog.medallion.gold_orders' AS table_fqn, TRUE AS dq_passed, 12400 AS file_count, 18.5 AS avg_file_mb UNION ALL
  SELECT 'lakehouse_silver.customers', FALSE, 42, 240.0 UNION ALL
  SELECT 'lakehouse_gold.regional_revenue_v', TRUE, 12, 256.0
)
SELECT
  table_fqn,
  dq_passed,
  file_count,
  avg_file_mb,
  CASE
    WHEN NOT dq_passed THEN 'ROLLBACK_WAP_BRANCH'
    WHEN file_count > 1000 AND avg_file_mb < 32.0 THEN 'SCHEDULE_ICEBERG_COMPACTION'
    ELSE 'HEALTHY'
  END AS recommended_action
FROM table_health
ORDER BY table_fqn ASC;
