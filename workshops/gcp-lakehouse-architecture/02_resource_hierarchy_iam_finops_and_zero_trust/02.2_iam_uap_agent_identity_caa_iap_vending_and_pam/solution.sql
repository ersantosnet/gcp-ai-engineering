-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 02.2 Solution [LIVE-CORE] — Standing admin & bucket backdoor remediation SQL.

-- 1. Flag standing BigLake admins (candidates for PAM JIT) and direct GCS bucket backdoors
SELECT
  s.identity_principal,
  s.identity_type,
  s.iam_role,
  s.full_resource_name,
  CASE
    WHEN s.iam_role = 'roles/biglake.admin' THEN 'CONVERT_TO_PAM_JIT_ENTITLEMENT'
    WHEN s.iam_role IN ('roles/storage.objectViewer', 'roles/storage.objectAdmin')
      THEN 'ENFORCE_CREDENTIAL_VENDING_AFTER_SIM_CHECK'
    ELSE 'REVIEW'
  END AS remediation_track
FROM `${PROJECT_ID}.${BQ_DATASET}.iam_policy_analyzer_snapshot` AS s
WHERE s.snapshot_date = CURRENT_DATE()
  AND s.iam_role IN (
    'roles/biglake.admin',
    'roles/storage.objectViewer',
    'roles/storage.objectAdmin'
  )
  AND NOT ENDS_WITH(s.identity_principal, '@gcp-sa-biglake.iam.gserviceaccount.com')
ORDER BY remediation_track, s.identity_principal;

-- 2. Revoke standing schema admin privilege before moving engineers onto PAM JIT grants
REVOKE `roles/bigquery.admin`
ON SCHEMA `${PROJECT_ID}.${BQ_DATASET}`
FROM 'group:all-analysts@acme.example.com';

-- 3. Grant discovery-only metadata visibility while routing table reads via table ACLs
GRANT `roles/bigquery.metadataViewer`
ON SCHEMA `${PROJECT_ID}.${BQ_DATASET}`
TO 'group:all-analysts@acme.example.com';

-- 4. Verify read-only 4-part Lakehouse Iceberg REST catalog query (P.C.N.T)
SELECT
  order_id,
  region,
  total_usd
FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
WHERE order_date >= DATE '2026-01-01'
ORDER BY order_date DESC
LIMIT 10;
