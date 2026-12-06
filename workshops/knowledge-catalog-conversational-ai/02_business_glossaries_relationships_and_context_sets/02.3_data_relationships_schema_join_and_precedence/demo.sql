-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 02.3: Verified four-vertical `schema-join` queries and grain-preservation checks.

-- 1. Grain-preservation audit: confirms zero unexpected many-to-many fan-out on every approved join.
SELECT
  'retail: orders -> products (product_id)' AS join_edge,
  (SELECT COUNT(*) FROM `kc_ai_workshop.thelook_orders_copy`) AS left_row_count,
  COUNT(*) AS joined_row_count,
  COUNT(*) = (SELECT COUNT(*) FROM `kc_ai_workshop.thelook_orders_copy`) AS grain_preserved
FROM `kc_ai_workshop.thelook_orders_copy` AS o
INNER JOIN `kc_ai_workshop.thelook_products_copy` AS p
  ON o.product_id = p.product_id
UNION ALL
SELECT
  'fintech: loan_ledger -> acct_balances (acct_id)' AS join_edge,
  (SELECT COUNT(*) FROM `kc_ai_workshop.fintech_loan_ledger`) AS left_row_count,
  COUNT(*) AS joined_row_count,
  COUNT(*) = (SELECT COUNT(*) FROM `kc_ai_workshop.fintech_loan_ledger`) AS grain_preserved
FROM `kc_ai_workshop.fintech_loan_ledger` AS l
INNER JOIN `kc_ai_workshop.fintech_acct_balances` AS b
  ON l.acct_id = b.acct_id
UNION ALL
SELECT
  'insurance: claims_txn -> policy_master (policy_id)' AS join_edge,
  (SELECT COUNT(*) FROM `kc_ai_workshop.ins_claims_txn`) AS left_row_count,
  COUNT(*) AS joined_row_count,
  COUNT(*) = (SELECT COUNT(*) FROM `kc_ai_workshop.ins_claims_txn`) AS grain_preserved
FROM `kc_ai_workshop.ins_claims_txn` AS c
INNER JOIN `kc_ai_workshop.ins_policy_master` AS pm
  ON c.policy_id = pm.policy_id
UNION ALL
SELECT
  'healthcare: encounters -> readmission_flags -> provider_dim' AS join_edge,
  (SELECT COUNT(*) FROM `kc_ai_workshop.hc_encounters`) AS left_row_count,
  COUNT(*) AS joined_row_count,
  COUNT(*) = (SELECT COUNT(*) FROM `kc_ai_workshop.hc_encounters`) AS grain_preserved
FROM `kc_ai_workshop.hc_encounters` AS e
INNER JOIN `kc_ai_workshop.hc_readmission_flags` AS r
  ON e.encounter_id = r.encounter_id
INNER JOIN `kc_ai_workshop.hc_provider_dim` AS pr
  ON e.provider_id = pr.provider_id
ORDER BY join_edge;

-- 2. FinTech verified join: average deposit cushion & default share by account tier.
SELECT
  b.tier_cd,
  COUNT(l.loan_id) AS loan_count,
  ROUND(SUM(l.prin_bal_usd), 2) AS total_principal_usd,
  ROUND(AVG(b.eod_bal_usd), 2) AS avg_linked_eod_balance_usd,
  ROUND(SAFE_DIVIDE(COUNTIF(l.dpd_bkt_cd = 'B4' OR l.woff_flg = 1), COUNT(*)), 4)
    AS regulatory_default_rate
FROM `kc_ai_workshop.fintech_loan_ledger` AS l
INNER JOIN `kc_ai_workshop.fintech_acct_balances` AS b
  ON l.acct_id = b.acct_id
GROUP BY b.tier_cd
ORDER BY total_principal_usd DESC;

-- 3. Fan-out trap contrast: naive flat join duplicates `earned_premium_usd` on multi-claim policies
--    vs pre-aggregated policy-level premium denominator.
WITH
  naive_flat_join AS (
    SELECT
      pm.lob,
      ROUND(SUM(pm.earned_premium_usd), 2) AS naive_duplicated_premium_usd
    FROM `kc_ai_workshop.ins_claims_txn` AS c
    INNER JOIN `kc_ai_workshop.ins_policy_master` AS pm
      ON c.policy_id = pm.policy_id
    GROUP BY pm.lob
  ),
  true_policy_premium AS (
    SELECT
      lob,
      ROUND(SUM(earned_premium_usd), 2) AS true_earned_premium_usd
    FROM `kc_ai_workshop.ins_policy_master`
    GROUP BY lob
  )
SELECT
  t.lob,
  t.true_earned_premium_usd,
  n.naive_duplicated_premium_usd,
  ROUND(n.naive_duplicated_premium_usd - t.true_earned_premium_usd, 2) AS premium_distortion_usd
FROM true_policy_premium AS t
INNER JOIN naive_flat_join AS n
  ON t.lob = n.lob
ORDER BY t.lob;
