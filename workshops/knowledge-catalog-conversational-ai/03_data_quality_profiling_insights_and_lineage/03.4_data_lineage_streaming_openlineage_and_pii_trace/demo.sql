-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.4: Safe aggregate-only PII exposure audit for `kc_ai_workshop.stg_pii_leak_demo`.
-- Counts exposed rows by account tier without projecting or dumping any raw `contact_email` values.

SELECT
  tier_cd,
  COUNT(*) AS exposed_row_count,
  COUNTIF(contact_email IS NOT NULL) AS non_null_contact_emails,
  COUNT(DISTINCT acct_id) AS distinct_accounts,
  ROUND(AVG(eod_bal_usd), 2) AS avg_eod_bal_usd
FROM `kc_ai_workshop.stg_pii_leak_demo`
GROUP BY tier_cd
ORDER BY tier_cd;
