-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 02.1 Exercise [LIVE-OPT-IN]: Complete the Bridge multi-tenancy RLS policy
-- and least-privilege domain-compute GRANT.
-- Starter SQL is syntactically valid for dry-run tooling; replace the TODO sections.

CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.internal_finance_ledger` (
  tenant_id STRING NOT NULL,
  entry_id STRING NOT NULL,
  cost_center STRING NOT NULL,
  amount_usd NUMERIC NOT NULL,
  posted_date DATE NOT NULL
)
PARTITION BY posted_date
CLUSTER BY tenant_id, cost_center
OPTIONS (
  description = 'Starter internal single-org pooled finance ledger table'
);

-- TODO 1: Replace the placeholder FILTER USING (FALSE) predicate so members of
-- 'group:finance-analysts@acme.example.com' read ONLY rows matching their tenant_id
-- in `${PROJECT_ID}.${BQ_DATASET}.internal_tenant_membership` (internal single-org only!).
CREATE OR REPLACE ROW ACCESS POLICY rap_finance_tenant_starter
ON `${PROJECT_ID}.${BQ_DATASET}.internal_finance_ledger`
GRANT TO ('group:finance-analysts@acme.example.com')
FILTER USING (FALSE);

-- TODO 2: Grant `roles/bigquery.dataViewer` (never admin) on internal_finance_ledger
-- to 'group:finance-analysts@acme.example.com' and aggregate totals by tenant_id.
SELECT
  tenant_id,
  COUNT(*) AS entry_count
FROM `${PROJECT_ID}.${BQ_DATASET}.internal_finance_ledger`
WHERE posted_date >= DATE '2026-01-01'
GROUP BY tenant_id
LIMIT 10;
