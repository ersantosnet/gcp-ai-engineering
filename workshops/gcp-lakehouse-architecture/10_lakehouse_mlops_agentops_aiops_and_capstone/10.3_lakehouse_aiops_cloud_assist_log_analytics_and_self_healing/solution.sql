-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 10.3 Solution [LIVE-CORE]: Correlate SecOps GCP_CLOUDAUDIT with GCP_DLP_CONTEXT & IAM.

WITH audit_events AS (
  SELECT TIMESTAMP '2026-11-26 05:00:00+00' AS hour_time_bucket, 'principal://agent-gold' AS principal, 'lakehouse_silver.customers' AS table_fqn, 64 AS read_count, 920.0 AS scanned_mb UNION ALL
  SELECT TIMESTAMP '2026-11-26 05:00:00+00', 'principal://agent-steward', 'lakehouse_silver.customers', 12, 85.0 UNION ALL
  SELECT TIMESTAMP '2026-11-26 05:00:00+00', 'principal://agent-bi', 'lakehouse_gold.regional_revenue_v', 82, 240.0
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
  a.scanned_mb,
  d.sensitivity_level,
  d.predicted_infotype,
  CASE
    WHEN d.sensitivity_level = 'HIGH' AND a.read_count >= 50 THEN 'CRITICAL_SOC_TRIAGE'
    WHEN d.sensitivity_level = 'HIGH' AND a.read_count >= 10 THEN 'WARN_REVIEW'
    ELSE 'OK'
  END AS soc_severity
FROM audit_events AS a
INNER JOIN dlp_context AS d
  ON a.table_fqn = d.table_fqn
WHERE a.hour_time_bucket >= TIMESTAMP '2026-11-26 00:00:00+00'
ORDER BY
  CASE
    WHEN d.sensitivity_level = 'HIGH' AND a.read_count >= 50 THEN 0
    WHEN d.sensitivity_level = 'HIGH' AND a.read_count >= 10 THEN 1
    ELSE 2
  END ASC,
  a.read_count DESC;
