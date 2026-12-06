-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 02.1 Solution [LIVE-OPT-IN]: Least-privilege domain-compute GRANT,
-- internal single-organization Bridge RLS policy, and tenant summary query.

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
  description = 'Internal single-org pooled finance ledger (Bridge standard tier)',
  labels = [('plane', 'storage_host'), ('tenancy', 'bridge'), ('domain', 'finance')]
);

-- Least-privilege table-level reader role; query execution bills the Finance compute project.
GRANT `roles/bigquery.dataViewer`
ON TABLE `${PROJECT_ID}.${BQ_DATASET}.internal_finance_ledger`
TO 'group:finance-analysts@acme.example.com';

-- Single-organization internal Row-Level Access Policy (auto-manages filteredDataViewer).
CREATE OR REPLACE ROW ACCESS POLICY rap_finance_tenant_isolation
ON `${PROJECT_ID}.${BQ_DATASET}.internal_finance_ledger`
GRANT TO ('group:finance-analysts@acme.example.com')
FILTER USING (
  tenant_id IN (
    SELECT m.tenant_id
    FROM `${PROJECT_ID}.${BQ_DATASET}.internal_tenant_membership` AS m
    WHERE LOWER(m.user_email) = LOWER(SESSION_USER())
      AND m.domain_role = 'finance_reader'
  )
);

-- Dedicated audit summary filtered by partition date to bound bytes billed.
SELECT
  tenant_id,
  cost_center,
  COUNT(*) AS entry_count,
  ROUND(SUM(amount_usd), 2) AS net_amount_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.internal_finance_ledger`
WHERE posted_date >= DATE '2026-01-01'
GROUP BY tenant_id, cost_center
ORDER BY net_amount_usd DESC
LIMIT 25;
