-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.1 Exercise [LIVE-CORE]: Complete the CoW Clone, 14-Day Snapshot & Delta Diff.
-- Syntactically valid starter query; replace TODO blocks to complete the lab.

-- TODO 1: Create a writable QA clone `${PROJECT_ID}.${BQ_DATASET}.l031_ex_qa_clone`
--         from `${PROJECT_ID}.lakehouse_bronze.l031_orders_base` with a 48-hour expiration.

-- TODO 2: Create an immutable snapshot `${PROJECT_ID}.${BQ_DATASET}.l031_ex_audit_snap`
--         from `${PROJECT_ID}.lakehouse_bronze.l031_orders_base` with a 14-day expiration.

-- TODO 3: Replace this starter SELECT with a query showing rows present only in the QA clone.
SELECT
  order_id,
  region,
  status,
  total_usd
FROM `${PROJECT_ID}.lakehouse_bronze.l031_orders_base`
WHERE order_date >= DATE '2026-06-01'
ORDER BY order_id
LIMIT 20;
