-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 01.1 Exercise SQL:
-- TODO: Replace this starter query to aggregate order_count and gross_revenue_usd by region
-- from the 4-part Lakehouse Iceberg REST table `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
-- filtered to order_date >= DATE '2026-01-01', ordered by gross_revenue_usd DESC, LIMIT 20.

SELECT
  'TODO_REPLACE_WITH_4PART_PCNT_QUERY' AS status,
  DATE '2026-01-01' AS min_order_date;
