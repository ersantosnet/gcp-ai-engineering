-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.3 Solution [LIVE-CORE]: RANGE<DATE> Overlap Audit & Logical Silver As-Of View.

-- 1. Logical Silver view (0 extra storage bytes; avoids unnecessary hop when concurrency is low).
CREATE OR REPLACE VIEW `${PROJECT_ID}.lakehouse_silver.l033_sales_asof_tier_v`
OPTIONS (
  description = 'Logical Silver view resolving exact point-in-time customer tier via RANGE_CONTAINS'
)
AS
SELECT
  f.sale_id,
  f.sale_date,
  f.customer_id,
  s.tier AS tier_at_sale,
  s.region,
  f.net_paid_usd
FROM `${PROJECT_ID}.lakehouse_gold.l033_fact_store_sales` AS f
INNER JOIN `${PROJECT_ID}.lakehouse_silver.l033_hub_customer` AS h
  ON f.customer_id = h.customer_id
INNER JOIN `${PROJECT_ID}.lakehouse_silver.l033_sat_customer_tier` AS s
  ON h.customer_hk = s.customer_hk
  AND RANGE_CONTAINS(s.valid_period, f.sale_date);

-- 2. Quality gate: detect overlapping RANGE<DATE> SCD2 periods per customer hash key
--    (catches both cross-tier and same-tier overlaps, plus exact duplicate intervals).
WITH numbered_tiers AS (
  SELECT
    customer_hk,
    tier,
    valid_period,
    ROW_NUMBER() OVER (
      PARTITION BY customer_hk
      ORDER BY RANGE_START(valid_period), RANGE_END(valid_period), tier, region, record_source
    ) AS row_seq
  FROM `${PROJECT_ID}.lakehouse_silver.l033_sat_customer_tier`
)
SELECT
  a.customer_hk,
  a.tier AS tier_a,
  b.tier AS tier_b,
  RANGE_INTERSECT(a.valid_period, b.valid_period) AS overlap_window
FROM numbered_tiers AS a
INNER JOIN numbered_tiers AS b
  ON a.customer_hk = b.customer_hk
  AND a.row_seq < b.row_seq
  AND RANGE_OVERLAPS(a.valid_period, b.valid_period);

-- 3. Summarize revenue grouped by historical tier active on each sale_date.
SELECT
  tier_at_sale,
  region,
  COUNT(*) AS sale_count,
  SUM(net_paid_usd) AS net_revenue_usd
FROM `${PROJECT_ID}.lakehouse_silver.l033_sales_asof_tier_v`
GROUP BY tier_at_sale, region
ORDER BY tier_at_sale, region;
