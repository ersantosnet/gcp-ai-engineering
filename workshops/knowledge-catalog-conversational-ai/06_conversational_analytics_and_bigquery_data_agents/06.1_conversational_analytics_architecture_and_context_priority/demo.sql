-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 06.1: P1 Verified Parameterized KPI Queries (`ExampleQuery` templates)
-- All queries target GOLD certified tables in `kc_ai_workshop`, use typed `@param`
-- placeholders, and pass `kc_ai_lab.sql_guard.validate_sql_guardrails` per statement.

-- P1-A: Retail Net Realized Margin by category for a target region and start date.
-- Parameters: @region (STRING), @start_date (DATE)
-- Excludes 'Cancelled' and 'Returned' orders; never reads tmp_retail_revenue_dump_v2.
SELECT
  category,
  COUNT(DISTINCT order_id) AS completed_orders,
  ROUND(SUM(net_amount), 2) AS active_order_revenue_usd,
  ROUND(SUM((sale_price - unit_cost) * quantity), 2) AS net_realized_margin_usd,
  ROUND(
    SAFE_DIVIDE(
      SUM((sale_price - unit_cost) * quantity),
      SUM(net_amount)
    ) * 100.0,
    2
  ) AS realized_margin_pct
FROM `kc_ai_workshop.retail_fct_orders_certified`
WHERE region = @region
  AND order_date >= @start_date
  AND status NOT IN ('Cancelled', 'Returned')
GROUP BY category
ORDER BY net_realized_margin_usd DESC;

-- P1-B: FinTech Regulatory Default vs. 30+ DPD Delinquency and decimal coupon rate.
-- Parameters: @prod_seg_cd (STRING)
-- Regulatory Default: dpd_bkt_cd = 'B4' OR woff_flg = 1.
-- 30+ DPD Delinquency: dpd_bkt_cd IN ('B2', 'B3', 'B4').
SELECT
  prod_seg_cd,
  COUNT(*) AS loan_count,
  ROUND(SUM(prin_bal_usd), 2) AS total_principal_usd,
  COUNTIF(dpd_bkt_cd IN ('B2', 'B3', 'B4')) AS delinquent_30plus_count,
  COUNTIF(dpd_bkt_cd = 'B4' OR woff_flg = 1) AS regulatory_default_count,
  ROUND(
    SAFE_DIVIDE(
      COUNTIF(dpd_bkt_cd = 'B4' OR woff_flg = 1),
      COUNT(*)
    ) * 100.0,
    2
  ) AS regulatory_default_pct,
  ROUND(AVG(int_accr_bp / 10000.0), 4) AS avg_interest_rate_decimal
FROM `kc_ai_workshop.fintech_loan_ledger`
WHERE prod_seg_cd = @prod_seg_cd
GROUP BY prod_seg_cd;

-- P1-C: Healthcare Ops 30-Day Unplanned Readmission Rate (100% synthetic non-PHI).
-- Parameters: @network_region (STRING)
-- Excludes planned transfers and AMA/EXPIRED/HOSPICE discharge codes per SOP-HC-03.
SELECT
  p.network_region,
  p.department,
  COUNT(e.encounter_id) AS eligible_encounters,
  COUNTIF(r.readmitted_within_30d) AS unplanned_readmissions_30d,
  ROUND(
    SAFE_DIVIDE(
      COUNTIF(r.readmitted_within_30d),
      COUNT(e.encounter_id)
    ) * 100.0,
    2
  ) AS unplanned_readmission_rate_pct
FROM `kc_ai_workshop.hc_encounters` AS e
INNER JOIN `kc_ai_workshop.hc_readmission_flags` AS r
  ON e.encounter_id = r.encounter_id
INNER JOIN `kc_ai_workshop.hc_provider_dim` AS p
  ON e.provider_id = p.provider_id
WHERE p.network_region = @network_region
  AND e.is_planned_transfer = FALSE
  AND e.discharge_code NOT IN ('AMA', 'EXPIRED', 'HOSPICE')
GROUP BY p.network_region, p.department
ORDER BY unplanned_readmission_rate_pct DESC;
