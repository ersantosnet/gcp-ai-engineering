-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 02.2 [LIVE-CORE] — Break-It #3: Direct bucket backdoor detection via
-- Policy Analyzer BigQuery Export + 90-day pre-rollout impact check + least-privilege SQL.

-- 1. Representative Policy Analyzer BigQuery Export table schema (in us-central1)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.iam_policy_analyzer_snapshot` (
  snapshot_date DATE NOT NULL,
  full_resource_name STRING NOT NULL,
  iam_role STRING NOT NULL,
  iam_permission STRING NOT NULL,
  identity_principal STRING NOT NULL,
  identity_type STRING NOT NULL
)
PARTITION BY snapshot_date
CLUSTER BY full_resource_name, iam_role
OPTIONS (
  description = 'Policy Analyzer BigQuery export schema for Lakehouse IAM regression checks'
);

-- 2. Representative 90-day Cloud Audit Log summary table for pre-rollout impact replay
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.iam_access_activity_90d` (
  event_date DATE NOT NULL,
  identity_principal STRING NOT NULL,
  full_resource_name STRING NOT NULL,
  iam_permission STRING NOT NULL,
  access_path STRING NOT NULL,
  request_count INT64 NOT NULL
)
PARTITION BY event_date
CLUSTER BY identity_principal, access_path
OPTIONS (
  description = 'Aggregated 90-day GCS vs Iceberg REST access patterns for safe IAM refactors'
);

-- 3. Break-It #3 Audit Query: Find direct GCS bucket backdoors & classify revocation risk
WITH direct_bucket_grants AS (
  SELECT
    full_resource_name,
    iam_role,
    iam_permission,
    identity_principal
  FROM `${PROJECT_ID}.${BQ_DATASET}.iam_policy_analyzer_snapshot`
  WHERE snapshot_date = CURRENT_DATE()
    AND full_resource_name LIKE '//storage.googleapis.com/projects/_/buckets/${GCS_BUCKET}%'
    AND iam_permission IN ('storage.objects.get', 'storage.objects.list')
    AND NOT ENDS_WITH(identity_principal, '@gcp-sa-biglake.iam.gserviceaccount.com')
),
recent_usage AS (
  SELECT
    identity_principal,
    iam_permission,
    SUM(IF(access_path = 'DIRECT_GCS', request_count, 0)) AS direct_gcs_calls,
    SUM(IF(access_path = 'ICEBERG_REST_VENDED', request_count, 0)) AS vended_calls
  FROM `${PROJECT_ID}.${BQ_DATASET}.iam_access_activity_90d`
  WHERE event_date >= DATE_SUB(CURRENT_DATE(), INTERVAL 90 DAY)
  GROUP BY identity_principal, iam_permission
)
SELECT
  g.identity_principal,
  g.iam_role,
  g.iam_permission,
  COALESCE(u.direct_gcs_calls, 0) AS direct_gcs_calls_90d,
  COALESCE(u.vended_calls, 0) AS vended_calls_90d,
  CASE
    WHEN COALESCE(u.direct_gcs_calls, 0) > 0 THEN 'BLOCK_MIGRATE_TO_MANAGED_FOLDER_FIRST'
    WHEN COALESCE(u.vended_calls, 0) > 0 THEN 'REVOKE_BUCKET_USE_CREDENTIAL_VENDING'
    ELSE 'SAFE_TO_REVOKE_UNUSED'
  END AS rollout_decision
FROM direct_bucket_grants AS g
LEFT JOIN recent_usage AS u
  ON g.identity_principal = u.identity_principal
 AND g.iam_permission = u.iam_permission
ORDER BY direct_gcs_calls_90d DESC, g.identity_principal;

-- 4. Least-privilege BigQuery table access & explicit revocation of over-broad analyst role
-- (Replace 'domain:example.com' with your organization's scoped Google Groups in production.)
GRANT `roles/bigquery.dataViewer`
ON TABLE `${PROJECT_ID}.${BQ_DATASET}.gold_orders`
TO 'domain:example.com';

REVOKE `roles/bigquery.dataEditor`
ON TABLE `${PROJECT_ID}.${BQ_DATASET}.gold_orders`
FROM 'domain:example.com';
