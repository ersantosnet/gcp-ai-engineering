-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 02.3 Exercise [LIVE-OPT-IN] — GDPR Crypto-Shredding & Security Lakehouse SQL.
-- Starter SQL is syntactically valid; complete the TODO clauses.

-- TODO 1: Write a DELETE statement removing keyset row subject_id = 'SUBJ-0042' from
-- `${PROJECT_ID}.${BQ_DATASET}.gdpr_subject_keysets` to crypto-shred all historical copies.
SELECT
  subject_id,
  kms_key_uri
FROM `${PROJECT_ID}.${BQ_DATASET}.gdpr_subject_keysets`
WHERE subject_id = 'SUBJ-0042'
LIMIT 5;

-- TODO 2: Filter `${PROJECT_ID}.security_log_analytics._AllLogs` for VPC-SC Dry-Run or
-- Enforced denials (status.code = 7) on `biglake.googleapis.com` and `dataplex.googleapis.com`,
-- and count events by service_name, method_name, and principal_email.
SELECT
  proto_payload.audit_log.service_name AS service_name,
  COUNT(*) AS total_events
FROM `${PROJECT_ID}.security_log_analytics._AllLogs`
WHERE timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR)
GROUP BY service_name
LIMIT 10;
