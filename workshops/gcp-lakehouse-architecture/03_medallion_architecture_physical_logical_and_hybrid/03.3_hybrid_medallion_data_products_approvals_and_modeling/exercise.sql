-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.3 Exercise [LIVE-CORE]: Temporal RANGE<DATE> SCD2 Overlap Audit & As-Of Revenue.
-- Syntactically valid starter query; complete the TODO tasks below.

-- TODO 1: Write a data-quality query using `RANGE_OVERLAPS` / `RANGE_INTERSECT` over
--         `${PROJECT_ID}.lakehouse_silver.l033_sat_customer_tier` to detect conflicting intervals.

-- TODO 2: Create a logical Silver view joining `l033_fact_store_sales` to `l033_sat_customer_tier`
--         using `RANGE_CONTAINS(s.valid_period, f.sale_date)` without duplicating storage.

SELECT
  customer_id,
  sale_date,
  net_paid_usd
FROM `${PROJECT_ID}.lakehouse_gold.l033_fact_store_sales`
ORDER BY sale_date, customer_id
LIMIT 20;
