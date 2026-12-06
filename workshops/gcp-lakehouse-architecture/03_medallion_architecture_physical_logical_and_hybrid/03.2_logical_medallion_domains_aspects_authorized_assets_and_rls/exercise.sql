-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.2 Exercise [LIVE-CORE]: Lookup-Table Row-Level Security & Logical Gold View.
-- Syntactically valid starter query; complete the TODO statements below.

-- TODO 1: Create a regional entitlement mapping table
--         `${PROJECT_ID}.${BQ_DATASET}.l032_user_region_map` (user_email STRING, allowed_region STRING).

-- TODO 2: Attach a lookup-subquery ROW ACCESS POLICY matching `SESSION_USER()` on
--         `${PROJECT_ID}.${BQ_DATASET}.l032_orders_logical` (single-org only).

-- TODO 3: Create a logical Gold summary view inside `${PROJECT_ID}.lakehouse_silver`
--         so it inherits Authorized Dataset access without consuming a new source ACL slot.

SELECT
  region,
  COUNT(*) AS order_count,
  SUM(total_usd) AS revenue_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.l032_orders_logical`
WHERE status = 'COMPLETED'
GROUP BY region
ORDER BY region;
