-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 02.4 Exercise [LIVE-CORE] — Organization Chargeback & FOCUS Effective-Cost SQL.
-- Starter SQL is syntactically valid; complete the TODO aggregations.

-- TODO 1: Extend this query to compute (a) slot_hours = SUM(total_slot_ms) / 3600000.0,
-- (b) billed_tib = SUM(total_bytes_billed) / POW(1024, 4), and (c) separate ON_DEMAND vs
-- named reservation_id pools, grouped by project_id and the `app_hub_app` label.
SELECT
  project_id,
  COUNT(*) AS total_queries
FROM `region-${BQ_REGION}`.INFORMATION_SCHEMA.JOBS_BY_ORGANIZATION
WHERE creation_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  AND job_type = 'QUERY'
  AND state = 'DONE'
GROUP BY project_id
LIMIT 20;

-- TODO 2: Compute CUD / Savings-program discount percentage from v_lakehouse_focus_costs
-- using SAFE_DIVIDE(SUM(list_cost) - SUM(effective_cost), SUM(list_cost)) * 100.
SELECT
  service_name,
  SUM(effective_cost) AS effective_cost
FROM `${PROJECT_ID}.${BQ_DATASET}.v_lakehouse_focus_costs`
GROUP BY service_name
LIMIT 20;
