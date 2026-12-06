-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 01.1: Ungoverned NL2SQL failure baseline vs certified queries on `kc_ai_workshop`.

-- 1. Retail trap comparison: duplicate rows in `tmp_retail_revenue_dump_v2` plus
--    unfiltered Cancelled/Returned statuses vs certified `retail_fct_orders_certified`.
WITH
  ungoverned_trap AS (
    SELECT
      '1_ungoverned_tmp_dump' AS scenario,
      COUNT(*) AS row_count,
      COUNT(DISTINCT order_id) AS distinct_orders,
      ROUND(SUM(revenue_usd), 2) AS reported_revenue_usd
    FROM `kc_ai_workshop.tmp_retail_revenue_dump_v2`
  ),
  unfiltered_certified AS (
    SELECT
      '2_certified_unfiltered_status' AS scenario,
      COUNT(*) AS row_count,
      COUNT(DISTINCT order_id) AS distinct_orders,
      ROUND(SUM(net_amount), 2) AS reported_revenue_usd
    FROM `kc_ai_workshop.retail_fct_orders_certified`
  ),
  governed_certified AS (
    SELECT
      '3_certified_active_orders' AS scenario,
      COUNT(*) AS row_count,
      COUNT(DISTINCT order_id) AS distinct_orders,
      ROUND(SUM(net_amount), 2) AS reported_revenue_usd
    FROM `kc_ai_workshop.retail_fct_orders_certified`
    WHERE status NOT IN ('Cancelled', 'Returned')
  ),
  combined AS (
    SELECT * FROM ungoverned_trap
    UNION ALL
    SELECT * FROM unfiltered_certified
    UNION ALL
    SELECT * FROM governed_certified
  )
SELECT
  c.scenario,
  c.row_count,
  c.distinct_orders,
  c.reported_revenue_usd,
  ROUND(
    SAFE_DIVIDE(
      c.reported_revenue_usd - g.reported_revenue_usd,
      g.reported_revenue_usd
    ) * 100.0,
    2
  ) AS pct_inflation_vs_certified
FROM combined AS c
CROSS JOIN governed_certified AS g
ORDER BY c.scenario;

-- 2. Certified Retail Net Realized Margin by region (excluding Cancelled & Returned).
SELECT
  region,
  COUNT(*) AS active_orders,
  ROUND(SUM(net_amount), 2) AS active_order_revenue_usd,
  ROUND(SUM(gross_margin_usd), 2) AS net_realized_margin_usd,
  ROUND(SAFE_DIVIDE(SUM(gross_margin_usd), SUM(net_amount)) * 100.0, 2) AS margin_pct
FROM `kc_ai_workshop.retail_fct_orders_certified`
WHERE status NOT IN ('Cancelled', 'Returned')
GROUP BY region
ORDER BY net_realized_margin_usd DESC;

-- 3. FinTech cryptic column decoding: basis points (`int_accr_bp / 10000.0`),
--    Regulatory Default (`dpd_bkt_cd = 'B4' OR woff_flg = 1`) vs 30+ DPD (`B2`, `B3`, `B4`).
SELECT
  prod_seg_cd,
  COUNT(*) AS loan_count,
  ROUND(AVG(int_accr_bp), 2) AS raw_avg_int_accr_bp_trap,
  ROUND(AVG(int_accr_bp) / 10000.0, 6) AS avg_interest_rate_decimal,
  COUNTIF(dpd_bkt_cd = 'B4' OR woff_flg = 1) AS regulatory_default_loans,
  ROUND(SAFE_DIVIDE(COUNTIF(dpd_bkt_cd = 'B4' OR woff_flg = 1), COUNT(*)) * 100.0, 2)
    AS regulatory_default_pct,
  COUNTIF(dpd_bkt_cd IN ('B2', 'B3', 'B4')) AS dpd_30plus_loans,
  ROUND(SAFE_DIVIDE(COUNTIF(dpd_bkt_cd IN ('B2', 'B3', 'B4')), COUNT(*)) * 100.0, 2)
    AS dpd_30plus_pct
FROM `kc_ai_workshop.fintech_loan_ledger`
GROUP BY prod_seg_cd
ORDER BY prod_seg_cd;
