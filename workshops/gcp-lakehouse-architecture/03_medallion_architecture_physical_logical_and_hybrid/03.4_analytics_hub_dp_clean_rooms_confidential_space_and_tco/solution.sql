-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.4 Solution [LIVE-CORE]: Explicit-Clamping DP SUM & Median (PERCENTILE_CONT).

SELECT WITH DIFFERENTIAL_PRIVACY
  OPTIONS (
    epsilon = 1.5,
    delta = 0.0001,
    max_groups_contributed = 1,
    privacy_unit_column = customer_id
  )
  region,
  COUNT(*) AS noisy_customer_events,
  SUM(order_amount_usd, contribution_bounds_per_group => (0, 500)) AS noisy_regional_usd,
  PERCENTILE_CONT(
    order_amount_usd,
    0.5,
    contribution_bounds_per_row => (0, 500)
  ) AS noisy_median_order_usd
FROM `${PROJECT_ID}.lakehouse_gold.l034_partner_transactions`
GROUP BY region;
