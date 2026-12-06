-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 05.3 [LIVE-CORE] — Exercise SQL Starter (Reverse ETL Customer Profile Feature Row).
-- TODO: Join `${PROJECT_ID}.lakehouse_bronze.orders_raw` with `${PROJECT_ID}.lakehouse_silver.customers`
--       in us-central1 (excluding synthetic_email so no PII leaves the warehouse), build a
--       Bigtable-ready rowkey `CONCAT(c.region, '#', c.customer_id)`, and emit lifetime_orders,
--       lifetime_spend_usd, and a JSON pubsub_payload per customer.

SELECT
  'TODO_BUILD_REVERSE_ETL_CUSTOMER_PROFILE' AS exercise_status,
  '${BQ_REGION}' AS target_region;
