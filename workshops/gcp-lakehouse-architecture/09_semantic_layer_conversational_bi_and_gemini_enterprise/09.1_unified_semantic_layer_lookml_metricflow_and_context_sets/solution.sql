-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 09.1 Solution [LIVE-CORE]: Cross-layer semantic metric parity audit flagging
-- formula or status-filter drift relative to the canonical Context Set contract.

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
),
canonical AS (
  SELECT
    metric_name,
    formula_signature AS canonical_formula,
    required_status AS canonical_status
  FROM semantic_registry
  WHERE layer_name = 'context_set'
)
SELECT
  r.metric_name,
  r.layer_name,
  r.formula_signature,
  c.canonical_formula,
  r.required_status,
  c.canonical_status,
  (
    r.formula_signature != c.canonical_formula
    OR r.required_status != c.canonical_status
  ) AS has_drift
FROM semantic_registry AS r
INNER JOIN canonical AS c
  ON r.metric_name = c.metric_name
WHERE r.layer_name != 'context_set'
ORDER BY has_drift DESC, r.metric_name ASC, r.layer_name ASC
LIMIT 50;
