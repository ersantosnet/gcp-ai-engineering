-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 04.3 Exercise [LIVE-CORE]: Trace downstream PII exposure by target GCP region
-- and verify virtual INFORMATION_SCHEMA assets are filtered out before catalog enrichment.
--
-- TODO:
--   1. Filter out any asset whose FQN contains `INFORMATION_SCHEMA` (case-insensitive).
--   2. Group downstream PII-exposed assets by `target_region`.
--   3. Return `target_region`, `pii_asset_count`, and `cross_region_exposure` (target_region != 'us-central1').

WITH candidate_nodes AS (
  SELECT 'acme.lakehouse_silver.customers' AS fqn, 'us-central1' AS target_region, TRUE AS has_pii
  UNION ALL
  SELECT 'acme.lakehouse_workshop.INFORMATION_SCHEMA.COLUMNS', 'us-central1', FALSE
  UNION ALL
  SELECT 'acme.lakehouse_dr.customer_support_360', 'us-east4', TRUE
  UNION ALL
  SELECT 'acme.ml_serving.churn_feature_view', 'us-east4', TRUE
)
SELECT
  fqn,
  target_region,
  has_pii
FROM candidate_nodes
ORDER BY target_region, fqn
LIMIT 25;
