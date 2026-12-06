-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 09.1 Exercise [LIVE-CORE]: Audit cross-layer metric parity between SQL, LookML,
-- dbt MetricFlow, and Knowledge Studio Context Sets.
--
-- TODO:
--   1. Compare each semantic layer's `formula_signature` and `required_status` against the
--      canonical `'context_set'` contract.
--   2. Add a boolean column `has_drift` set to TRUE when either field differs from canonical.
--   3. Return only metrics and layers with drift (or summarize drift count per metric_name).

WITH semantic_registry AS (
  SELECT
    'net_revenue_usd' AS metric_name,
    'context_set' AS layer_name,
    'SUM(total_usd - COALESCE(refund_usd, 0))' AS formula_signature,
    'COMPLETED' AS required_status
  UNION ALL
  SELECT
    'net_revenue_usd',
    'lookml',
    'SUM(total_usd - COALESCE(refund_usd, 0))',
    'COMPLETED'
  UNION ALL
  SELECT
    'net_revenue_usd',
    'metricflow',
    'SUM(total_usd)',
    'COMPLETED,SHIPPED'
  UNION ALL
  SELECT
    'completed_order_count',
    'context_set',
    'COUNT(DISTINCT order_id)',
    'COMPLETED'
  UNION ALL
  SELECT
    'completed_order_count',
    'lookml',
    'COUNT(DISTINCT order_id)',
    'COMPLETED'
)
SELECT
  metric_name,
  layer_name,
  formula_signature,
  required_status
FROM semantic_registry
ORDER BY metric_name, layer_name
LIMIT 25;
