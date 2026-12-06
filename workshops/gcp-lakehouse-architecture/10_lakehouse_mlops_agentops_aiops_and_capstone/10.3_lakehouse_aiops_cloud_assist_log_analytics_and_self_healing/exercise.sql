-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 10.3 Exercise [LIVE-CORE]: Correlate GCP_CLOUDAUDIT reads with GCP_DLP_CONTEXT sensitivity.
-- TODO:
--   1. Join `audit_events` with `dlp_context` on `table_fqn`.
--   2. Flag any principal with `read_count >= 50` against a `'HIGH'` sensitivity table
--      as `'CRITICAL_SOC_TRIAGE'`, `'HIGH'` with `read_count >= 10` as `'WARN_REVIEW'`,
--      and all other rows as `'OK'`.

WITH audit_events AS (
  SELECT TIMESTAMP '2026-11-26 05:00:00+00' AS hour_time_bucket, 'principal://agent-gold' AS principal, 'lakehouse_silver.customers' AS table_fqn, 64 AS read_count UNION ALL
  SELECT TIMESTAMP '2026-11-26 05:00:00+00', 'principal://agent-bi', 'lakehouse_gold.regional_revenue_v', 82
),
dlp_context AS (
  SELECT 'lakehouse_silver.customers' AS table_fqn, 'HIGH' AS sensitivity_level, 'EMAIL_ADDRESS' AS predicted_infotype UNION ALL
  SELECT 'lakehouse_gold.regional_revenue_v', 'LOW', 'NONE'
)
SELECT
  a.hour_time_bucket,
  a.principal,
  a.table_fqn,
  a.read_count,
  d.sensitivity_level,
  'TODO_CLASSIFY_SOC_SEVERITY' AS soc_severity
FROM audit_events AS a
INNER JOIN dlp_context AS d
  ON a.table_fqn = d.table_fqn
ORDER BY a.read_count DESC;
