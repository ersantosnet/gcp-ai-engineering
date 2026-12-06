-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 02.1: Canonical four-vertical KPI verification matching `data/glossary_seed.json`.

-- 1. Retail KPIs: Net Realized Margin & Active Order Revenue (excludes Cancelled & Returned).
SELECT
  category,
  COUNT(*) AS active_orders,
  ROUND(SUM(net_amount), 2) AS active_order_revenue_usd,
  ROUND(SUM(gross_margin_usd), 2) AS net_realized_margin_usd,
  ROUND(SUM((sale_price - unit_cost) * quantity), 2) AS recomputed_margin_check_usd
FROM `kc_ai_workshop.retail_fct_orders_certified`
WHERE status NOT IN ('Cancelled', 'Returned')
GROUP BY category
ORDER BY net_realized_margin_usd DESC;

-- 2. FinTech KPIs: Regulatory Default, 30+ DPD Delinquency & Accrued Interest Rate (Decimal).
SELECT
  prod_seg_cd,
  COUNT(*) AS total_loans,
  ROUND(SAFE_DIVIDE(COUNTIF(dpd_bkt_cd = 'B4' OR woff_flg = 1), COUNT(*)), 4)
    AS regulatory_default_rate,
  ROUND(SAFE_DIVIDE(COUNTIF(dpd_bkt_cd IN ('B2', 'B3', 'B4')), COUNT(*)), 4)
    AS early_delinquency_30plus_rate,
  ROUND(AVG(int_accr_bp / 10000.0), 6) AS avg_accrued_interest_rate_decimal
FROM `kc_ai_workshop.fintech_loan_ledger`
GROUP BY prod_seg_cd
ORDER BY prod_seg_cd;

-- 3. Insurance KPI: Incurred Loss Ratio (ILR) with explicit NULL completeness count
--    so analysts see why `ins_claims_txn` triggers the Auto DQ gate before publication.
WITH
  policy_totals AS (
    SELECT
      lob,
      SUM(earned_premium_usd) AS earned_premium_usd
    FROM `kc_ai_workshop.ins_policy_master`
    GROUP BY lob
  ),
  claims_totals AS (
    SELECT
      p.lob,
      COUNT(*) AS claim_count,
      COUNTIF(c.paid_loss_usd IS NULL) AS null_paid_loss_claims,
      SUM(c.paid_loss_usd + c.ibnr_reserve_usd - c.subrogation_usd) AS complete_incurred_loss_usd
    FROM `kc_ai_workshop.ins_claims_txn` AS c
    INNER JOIN `kc_ai_workshop.ins_policy_master` AS p
      ON c.policy_id = p.policy_id
    GROUP BY p.lob
  )
SELECT
  p.lob,
  c.claim_count,
  c.null_paid_loss_claims,
  ROUND(c.complete_incurred_loss_usd, 2) AS complete_incurred_loss_usd,
  ROUND(p.earned_premium_usd, 2) AS earned_premium_usd,
  ROUND(SAFE_DIVIDE(c.complete_incurred_loss_usd, p.earned_premium_usd), 4)
    AS incurred_loss_ratio_complete_rows
FROM policy_totals AS p
INNER JOIN claims_totals AS c
  ON p.lob = c.lob
ORDER BY p.lob;

-- 4. Healthcare Operations KPI (100% synthetic non-PHI): 30-Day Unplanned Readmission Rate.
SELECT
  pr.department,
  COUNT(*) AS eligible_index_encounters,
  COUNTIF(r.readmitted_within_30d) AS unplanned_30d_readmissions,
  ROUND(SAFE_DIVIDE(COUNTIF(r.readmitted_within_30d), COUNT(*)), 4)
    AS unplanned_30d_readmission_rate
FROM `kc_ai_workshop.hc_encounters` AS e
INNER JOIN `kc_ai_workshop.hc_readmission_flags` AS r
  ON e.encounter_id = r.encounter_id
INNER JOIN `kc_ai_workshop.hc_provider_dim` AS pr
  ON e.provider_id = pr.provider_id
WHERE
  NOT e.is_planned_transfer
  AND e.discharge_code NOT IN ('AMA', 'EXPIRED', 'HOSPICE')
GROUP BY pr.department
ORDER BY unplanned_30d_readmission_rate DESC;
