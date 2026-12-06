-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 02.1 [LIVE-OPT-IN]: Compute-vs.-Storage split & Bridge multi-tenancy DDL.
-- All writable schemas are co-located in `${BQ_REGION}` (default `us-central1`).
-- NOTE: BigQuery Row-Level Security (RLS) is restricted to INTERNAL single-organization
-- tenants only; use Analytics Hub Clean Rooms with Differential Privacy across orgs.

-- 1. Storage-host dataset labeled for FinOps & governance inheritance
CREATE SCHEMA IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}`
OPTIONS (
  location = '${BQ_REGION}',
  description = 'Storage-host regional dataset separating data custody from domain compute',
  labels = [('plane', 'storage_host'), ('tenancy', 'bridge'), ('env', 'workshop')]
);

-- 2. Pooled internal multi-tenant Gold table clustered by tenant_id for partition/block pruning
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.internal_tenant_orders` (
  tenant_id STRING NOT NULL,
  order_id STRING NOT NULL,
  region STRING NOT NULL,
  cost_center STRING NOT NULL,
  total_usd NUMERIC NOT NULL,
  order_date DATE NOT NULL
)
PARTITION BY order_date
CLUSTER BY tenant_id, region
OPTIONS (
  description = 'Internal single-org pooled orders table (Bridge long-tail tier)'
);

-- 3. Internal tenant membership lookup table mapping corporate domain email to tenant_id
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.internal_tenant_membership` (
  user_email STRING NOT NULL,
  tenant_id STRING NOT NULL,
  domain_role STRING NOT NULL
)
CLUSTER BY user_email, tenant_id
OPTIONS (
  description = 'Synthetic internal team membership map using reserved example.com emails'
);

-- 4. Grant read-only dataset access to a domain-compute analyst group (zero storage-host admin)
GRANT `roles/bigquery.dataViewer`
ON SCHEMA `${PROJECT_ID}.${BQ_DATASET}`
TO 'group:retail-analysts@acme.example.com';

-- 5. Single-organization internal Row-Level Access Policy using lookup subquery
CREATE OR REPLACE ROW ACCESS POLICY rap_internal_tenant_isolation
ON `${PROJECT_ID}.${BQ_DATASET}.internal_tenant_orders`
GRANT TO ('group:retail-analysts@acme.example.com')
FILTER USING (
  tenant_id IN (
    SELECT m.tenant_id
    FROM `${PROJECT_ID}.${BQ_DATASET}.internal_tenant_membership` AS m
    WHERE LOWER(m.user_email) = LOWER(SESSION_USER())
  )
);

-- 6. Read-only cross-project domain summary over 4-part Lakehouse Iceberg REST catalog (P.C.N.T)
SELECT
  region,
  channel,
  COUNT(*) AS order_count,
  ROUND(SUM(total_usd), 2) AS gross_revenue_usd
FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
WHERE order_date >= DATE '2026-01-01'
GROUP BY region, channel
ORDER BY gross_revenue_usd DESC
LIMIT 20;
