-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 04.2 Exercise [LIVE-CORE]: Compute a Policy-as-Code DQ gate scorecard over
-- `lakehouse_bronze.orders_raw` with threshold pass/fail checks (`pass_ratio >= 0.99`).
--
-- TODO:
--   1. Add a `VALIDITY` check asserting `channel IN ('web', 'mobile', 'partner_api', 'store_pos')`.
--   2. Add a `COMPLETENESS` check asserting `customer_id IS NOT NULL AND TRIM(customer_id) != ''`.
--   3. Add a boolean column `gate_passed` evaluating `pass_ratio >= 0.99`.

SELECT
  'COMPLETENESS' AS dimension,
  'order_id_non_null' AS rule_name,
  COUNT(*) AS total_rows,
  COUNTIF(order_id IS NOT NULL) AS valid_rows,
  SAFE_DIVIDE(COUNTIF(order_id IS NOT NULL), COUNT(*)) AS pass_ratio
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw`
LIMIT 10;
