-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 02.3 Solution [LIVE-OPT-IN] — GDPR AEAD keyset deletion & Security Lakehouse triage.

-- 1. Execute immediate GDPR Article 17 crypto-shredding by deleting the subject's wrapped keyset
DELETE FROM `${PROJECT_ID}.${BQ_DATASET}.gdpr_subject_keysets`
WHERE subject_id = 'SUBJ-0042';

-- 2. Confirm zero decryptable keysets remain for the erased subject
SELECT
  c.subject_id,
  k.subject_id IS NOT NULL AS has_active_keyset
FROM `${PROJECT_ID}.${BQ_DATASET}.customers_aead_protected` AS c
LEFT JOIN `${PROJECT_ID}.${BQ_DATASET}.gdpr_subject_keysets` AS k
  ON c.subject_id = k.subject_id
WHERE c.subject_id = 'SUBJ-0042';

-- 3. Triage VPC-SC Dry-Run / Enforced denials (PERMISSION_DENIED, code = 7) across Lakehouse APIs
SELECT
  proto_payload.audit_log.service_name AS service_name,
  proto_payload.audit_log.method_name AS method_name,
  proto_payload.audit_log.authentication_info.principal_email AS principal,
  proto_payload.audit_log.resource_name AS resource_name,
  COUNT(*) AS denied_calls
FROM `${PROJECT_ID}.security_log_analytics._AllLogs`
WHERE timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR)
  AND proto_payload.audit_log.service_name IN (
    'biglake.googleapis.com',
    'dataplex.googleapis.com',
    'bigquery.googleapis.com',
    'storage.googleapis.com'
  )
  AND proto_payload.audit_log.status.code = 7
GROUP BY service_name, method_name, principal, resource_name
ORDER BY denied_calls DESC
LIMIT 50;

-- 4. Identify high-sensitivity buckets/datasets lacking CMEK from Cloud Asset Inventory export
SELECT
  name AS asset_name,
  asset_type,
  JSON_VALUE(resource.data, '$.location') AS asset_location,
  JSON_VALUE(resource.data, '$.encryption.defaultKmsKeyName') AS kms_key_name
FROM `${PROJECT_ID}.security_cai.cloud_assets_daily`
WHERE asset_type IN (
    'storage.googleapis.com/Bucket',
    'bigquery.googleapis.com/Dataset'
  )
  AND JSON_VALUE(resource.data, '$.encryption.defaultKmsKeyName') IS NULL
ORDER BY asset_type, asset_name
LIMIT 50;
