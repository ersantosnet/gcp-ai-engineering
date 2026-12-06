-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 04.3 Solution [LIVE-CORE]: Filter virtual INFORMATION_SCHEMA FQNs fail-closed
-- and aggregate multi-region downstream PII exposure for compliance impact reviews.

WITH candidate_nodes AS (
  SELECT 'acme.lakehouse_silver.customers' AS fqn, 'us-central1' AS target_region, TRUE AS has_pii
  UNION ALL
  SELECT 'acme.lakehouse_workshop.INFORMATION_SCHEMA.COLUMNS', 'us-central1', FALSE
  UNION ALL
  SELECT 'acme.lakehouse_gold.regional_revenue_v', 'us-central1', FALSE
  UNION ALL
  SELECT 'acme.lakehouse_dr.customer_support_360', 'us-east4', TRUE
  UNION ALL
  SELECT 'acme.ml_serving.churn_feature_view', 'us-east4', TRUE
),
catalog_eligible AS (
  SELECT
    fqn,
    target_region,
    has_pii
  FROM candidate_nodes
  WHERE NOT REGEXP_CONTAINS(LOWER(fqn), r'(^|\.)information_schema(\.|$)')
)
SELECT
  target_region,
  COUNT(*) AS total_eligible_assets,
  COUNTIF(has_pii) AS pii_asset_count,
  target_region != 'us-central1' AND COUNTIF(has_pii) > 0 AS cross_region_pii_exposure,
  ARRAY_AGG(IF(has_pii, fqn, NULL) IGNORE NULLS ORDER BY fqn) AS pii_assets
FROM catalog_eligible
GROUP BY target_region
ORDER BY cross_region_pii_exposure DESC, pii_asset_count DESC, target_region ASC;
