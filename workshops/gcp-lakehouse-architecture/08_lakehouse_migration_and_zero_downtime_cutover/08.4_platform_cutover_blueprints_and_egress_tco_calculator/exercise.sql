-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 08.4 [LIVE-CORE] — Exercise SQL Stub (Hypercare Rollback Trigger Query).
-- TODO:
-- 1. Add rollback trigger detection over hypercare telemetry: emit `'ROLLBACK_IMMEDIATE'`
--    when `ABS(financial_variance_usd) > 0.01`, `p99_to_sla_ratio > 3.0 AND breach_minutes >= 15`,
--    or `security_incident_count > 0`; otherwise emit `'STAY_ON_GCP'` (see `solution.sql`).

SELECT
  active_backend,
  COUNT(*) AS served_orders,
  SUM(total_usd) AS served_revenue_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.gold_orders_serving_v`
GROUP BY active_backend;
