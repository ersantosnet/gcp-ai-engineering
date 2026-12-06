-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 05.1 [LIVE-OPT-IN] — Exercise SQL Starter.
-- TODO 1: Replace the placeholder SELECT with a 4-part P.C.N.T aggregation over
--         `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
--         computing order_count, avg_order_usd, and gross_revenue_usd by region and channel.
-- TODO 2: Add a filtered ISO GQL traversal over
--         `${PROJECT_ID}.${BQ_DATASET}.lakehouse_commerce_graph` for customers in 'us-central1'.

SELECT
  'TODO_REPLACE_WITH_PCNT_MULTI_ENGINE_QUERY' AS exercise_status,
  '${BQ_REGION}' AS target_region,
  '${LAKEHOUSE_CATALOG}' AS target_catalog;
