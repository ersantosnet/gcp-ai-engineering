-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 04.3 [LIVE-CORE, Break-It #7]: Automatic BigQuery Lineage View,
-- Multi-Region Impact Analysis, and Column-Level PII Propagation via WITH RECURSIVE.

-- 1. Create a curated Gold view in `us-central1` so BigQuery automatically records lineage edges
--    from lakehouse_bronze.orders_raw and lakehouse_silver.customers -> gold_order_lineage_v
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.gold_order_lineage_v`
OPTIONS (
  description = 'Curated Gold view generating automated BigQuery -> Knowledge Catalog lineage (Lesson 04.3)'
) AS
SELECT
  o.order_id,
  o.region,
  c.tier,
  o.status,
  o.total_usd,
  DATE(o.order_ts) AS order_date
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw` AS o
INNER JOIN `${PROJECT_ID}.lakehouse_silver.customers` AS c
  ON o.customer_id = c.customer_id
WHERE o.status IN ('COMPLETED', 'SHIPPED');

-- 2. Cycle-bounded multi-region lineage impact analysis and PII propagation traversal
WITH RECURSIVE
  lineage_edges AS (
    SELECT
      'lakehouse_silver.customers' AS source_fqn,
      'us-central1' AS source_region,
      'lakehouse_gold.regional_revenue_v' AS target_fqn,
      'us-central1' AS target_region,
      FALSE AS propagates_pii
    UNION ALL
    SELECT
      'lakehouse_silver.customers',
      'us-central1',
      'lakehouse_gold.customer_support_360',
      'us-central1',
      TRUE
    UNION ALL
    SELECT
      'lakehouse_gold.customer_support_360',
      'us-central1',
      'lakehouse_dr.customer_support_360_replica',
      'us-east4',
      TRUE
    UNION ALL
    SELECT
      'lakehouse_dr.customer_support_360_replica',
      'us-east4',
      'ml_serving.churn_feature_view',
      'us-east4',
      TRUE
  ),
  impact AS (
    SELECT
      source_fqn AS root_fqn,
      target_fqn AS current_fqn,
      target_region AS current_region,
      propagates_pii AS pii_exposed,
      1 AS hop_depth,
      [source_fqn, target_fqn] AS path
    FROM lineage_edges
    WHERE source_fqn = 'lakehouse_silver.customers'
    UNION ALL
    SELECT
      i.root_fqn,
      e.target_fqn,
      e.target_region,
      i.pii_exposed AND e.propagates_pii AS pii_exposed,
      i.hop_depth + 1 AS hop_depth,
      ARRAY_CONCAT(i.path, [e.target_fqn]) AS path
    FROM impact AS i
    INNER JOIN lineage_edges AS e
      ON i.current_fqn = e.source_fqn
    WHERE i.hop_depth < 10
      AND NOT (e.target_fqn IN UNNEST(i.path))
  )
SELECT
  root_fqn,
  current_fqn AS impacted_asset,
  current_region AS asset_region,
  MIN(hop_depth) AS min_hops,
  LOGICAL_OR(pii_exposed) AS inherits_pii
FROM impact
GROUP BY root_fqn, impacted_asset, asset_region
ORDER BY min_hops ASC, impacted_asset ASC
LIMIT 50;
