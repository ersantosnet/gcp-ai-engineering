-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 02.3 [LIVE-OPT-IN] — GDPR AEAD Crypto-Shredding + Security Lakehouse SQL
-- (Cloud Logging Log Analytics `_AllLogs`, Google SecOps `udm_events`, Cloud Asset Inventory).

-- 1. Isolated per-subject KMS-wrapped AEAD keyset table (short Time Travel recommended)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.gdpr_subject_keysets` (
  subject_id STRING NOT NULL,
  wrapped_keyset BYTES NOT NULL,
  kms_key_uri STRING NOT NULL,
  created_ts TIMESTAMP NOT NULL
)
CLUSTER BY subject_id
OPTIONS (
  description = 'Per-subject wrapped AEAD keysets for immediate GDPR Article 17 crypto-shredding'
);

-- 2. Encrypted Silver customer table storing ciphertext only (safe across snapshots/backups)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.customers_aead_protected` (
  subject_id STRING NOT NULL,
  region STRING NOT NULL,
  encrypted_email BYTES NOT NULL,
  updated_ts TIMESTAMP NOT NULL
)
PARTITION BY DATE(updated_ts)
CLUSTER BY region, subject_id
OPTIONS (
  description = 'AEAD-encrypted PII rows; deleting subject keyset renders historical copies unreadable'
);

-- 3. Decrypt active subjects on read (returns NULL / omits shredded subjects immediately)
SELECT
  c.subject_id,
  c.region,
  AEAD.DECRYPT_STRING(
    KEYS.KEYSET_CHAIN(k.kms_key_uri, k.wrapped_keyset),
    c.encrypted_email,
    CAST(c.subject_id AS BYTES)
  ) AS decrypted_email
FROM `${PROJECT_ID}.${BQ_DATASET}.customers_aead_protected` AS c
INNER JOIN `${PROJECT_ID}.${BQ_DATASET}.gdpr_subject_keysets` AS k
  ON c.subject_id = k.subject_id
WHERE c.updated_ts >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
LIMIT 20;

-- 4. Security Lakehouse: Cloud Logging Log Analytics (_AllLogs) VPC-SC & BigLake audit query
SELECT
  TIMESTAMP_TRUNC(timestamp, HOUR) AS event_hour,
  proto_payload.audit_log.service_name AS service_name,
  proto_payload.audit_log.method_name AS method_name,
  proto_payload.audit_log.authentication_info.principal_email AS principal,
  proto_payload.audit_log.status.code AS status_code,
  COUNT(*) AS event_count
FROM `${PROJECT_ID}.security_log_analytics._AllLogs`
WHERE timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR)
  AND proto_payload.audit_log.service_name IN (
    'biglake.googleapis.com',
    'bigquery.googleapis.com',
    'secretmanager.googleapis.com'
  )
GROUP BY event_hour, service_name, method_name, principal, status_code
ORDER BY event_hour DESC, event_count DESC
LIMIT 50;

-- 5. Security Lakehouse: Correlate Google SecOps BYOBQ (`datalake.udm_events`, Standard/Enterprise)
-- with Cloud Asset Inventory daily snapshot
SELECT
  u.metadata.product_name AS source_product,
  u.principal.user.email_addresses[SAFE_OFFSET(0)] AS actor_email,
  u.target.resource.name AS target_resource,
  a.asset_type AS cai_asset_type,
  COUNT(*) AS alert_events
FROM `${PROJECT_ID}.datalake.udm_events` AS u
LEFT JOIN `${PROJECT_ID}.security_cai.cloud_assets_daily` AS a
  ON u.target.resource.name = a.name
WHERE u.metadata.event_timestamp.seconds >= UNIX_SECONDS(
    TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR)
  )
  AND u.security_result[SAFE_OFFSET(0)].action[SAFE_OFFSET(0)] = 'BLOCK'
GROUP BY source_product, actor_email, target_resource, cai_asset_type
ORDER BY alert_events DESC
LIMIT 25;

-- 6. Enterprise Plus Advanced BigQuery Export (`secops_linked_datalake.events`, Preview):
-- Always filter on partition column `hour_time_bucket` and project specific columns (avoid SELECT *)
SELECT
  hour_time_bucket,
  log_type,
  event_type,
  COUNT(*) AS udm_event_count
FROM `${PROJECT_ID}.secops_linked_datalake.events`
WHERE hour_time_bucket >= TIMESTAMP_TRUNC(
    TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 6 HOUR),
    HOUR
  )
  AND log_type IN ('GCP_CLOUDAUDIT', 'GCP_BIGQUERY_CONTEXT', 'GCP_IAM_CONTEXT', 'GCP_DLP_CONTEXT')
GROUP BY hour_time_bucket, log_type, event_type
ORDER BY hour_time_bucket DESC, udm_event_count DESC
LIMIT 40;
