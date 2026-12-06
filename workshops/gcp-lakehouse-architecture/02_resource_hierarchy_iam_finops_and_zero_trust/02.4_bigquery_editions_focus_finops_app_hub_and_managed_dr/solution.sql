-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 02.4 Solution [LIVE-CORE] — Org-wide App Hub Chargeback & FOCUS CUD Discount View.

-- 1. Organization-wide BigQuery chargeback attributed by project, reservation & App Hub label
SELECT
  project_id,
  COALESCE(reservation_id, 'ON_DEMAND') AS capacity_pool,
  COALESCE(
    (
      SELECT l.value
      FROM UNNEST(labels) AS l
      WHERE l.key = 'app_hub_app'
      LIMIT 1
    ),
    'unassigned'
  ) AS app_hub_application,
  COUNT(*) AS total_queries,
  ROUND(SUM(total_bytes_billed) / POW(1024, 4), 4) AS billed_tib,
  ROUND(SUM(total_slot_ms) / 3600000.0, 2) AS slot_hours
FROM `region-${BQ_REGION}`.INFORMATION_SCHEMA.JOBS_BY_ORGANIZATION
WHERE creation_time >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
  AND job_type = 'QUERY'
  AND state = 'DONE'
  AND error_result IS NULL
GROUP BY project_id, capacity_pool, app_hub_application
ORDER BY slot_hours DESC, billed_tib DESC
LIMIT 50;

-- 2. Service-level effective cost and Savings-program / CUD discount ratio over FOCUS view
SELECT
  service_name,
  region_id,
  ROUND(SUM(list_cost), 2) AS total_list_cost,
  ROUND(SUM(effective_cost), 2) AS total_effective_cost,
  ROUND(SUM(billed_cost), 2) AS total_billed_cost,
  ROUND(
    SAFE_DIVIDE(SUM(list_cost) - SUM(effective_cost), SUM(list_cost)) * 100.0,
    2
  ) AS effective_discount_pct
FROM `${PROJECT_ID}.${BQ_DATASET}.v_lakehouse_focus_costs`
GROUP BY service_name, region_id
ORDER BY total_effective_cost DESC
LIMIT 25;
