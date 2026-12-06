-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 02.2 Exercise [LIVE-CORE] — Break-It #3 SQL Challenge.
-- Starter SQL is syntactically valid; complete the TODO filters and REVOKE statement.

-- TODO 1: Filter `${PROJECT_ID}.${BQ_DATASET}.iam_policy_analyzer_snapshot` to flag
-- principals holding standing `roles/biglake.admin` or `roles/storage.objectViewer`
-- (excluding the BigLake service agent) so they can move to PAM JIT or Credential Vending.
SELECT
  identity_principal,
  iam_role,
  full_resource_name
FROM `${PROJECT_ID}.${BQ_DATASET}.iam_policy_analyzer_snapshot`
WHERE snapshot_date = CURRENT_DATE()
LIMIT 20;

-- TODO 2: Revoke standing `roles/bigquery.admin` from 'group:all-analysts@acme.example.com'
-- on schema `${PROJECT_ID}.${BQ_DATASET}` and replace with `roles/bigquery.metadataViewer`.
GRANT `roles/bigquery.metadataViewer`
ON SCHEMA `${PROJECT_ID}.${BQ_DATASET}`
TO 'group:all-analysts@acme.example.com';
