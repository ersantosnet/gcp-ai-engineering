-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.4 Exercise [LIVE-CORE]: Explicit-Clamping DP Query with SUM & PERCENTILE_CONT.
-- Syntactically valid starter query; replace with SELECT WITH DIFFERENTIAL_PRIVACY below.

-- TODO 1: Add `WITH DIFFERENTIAL_PRIVACY OPTIONS (epsilon = 1.5, delta = 0.0001,
--         max_groups_contributed = 1, privacy_unit_column = customer_id)`.
-- TODO 2: Compute clamped `SUM(order_amount_usd, contribution_bounds_per_group => (0, 500))`
--         and `PERCENTILE_CONT(order_amount_usd, 0.5, contribution_bounds_per_row => (0, 500))`.

SELECT
  region,
  COUNT(*) AS raw_count
FROM `${PROJECT_ID}.lakehouse_gold.l034_partner_transactions`
GROUP BY region
ORDER BY region;
