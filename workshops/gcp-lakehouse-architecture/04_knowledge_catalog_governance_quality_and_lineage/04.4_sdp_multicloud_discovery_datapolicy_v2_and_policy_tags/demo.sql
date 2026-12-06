-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 04.4 [LIVE-CORE, Break-It #8]: DataPolicy v2 Custom Masking UDF,
-- Deterministic Surrogate Hashing, and Column Policy-Tag Coverage Check (`us-central1`).
-- All customer records in `lakehouse_silver.customers` use synthetic `*.example.com` emails.

-- 1. Reusable SQL UDF compatible with BigQuery DataPolicy v2 custom masking routines
--    (preserves domain suffix for B2B tier analytics while redacting local-part PII)
CREATE OR REPLACE FUNCTION `${PROJECT_ID}.${BQ_DATASET}.mask_email_keep_domain`(email STRING)
RETURNS STRING
OPTIONS (
  description = 'Custom DataPolicy v2 email masking routine preserving only the domain segment'
) AS (
  CASE
    WHEN email IS NULL THEN NULL
    WHEN STRPOS(email, '@') > 1 THEN CONCAT('***@', SPLIT(email, '@')[SAFE_OFFSET(1)])
    ELSE '***'
  END
);

-- 2. Compare raw synthetic token layout vs EMAIL_MASK-style UDF vs SHA256 surrogate join key
--    (For reversible KMS-backed cross-engine AES-SIV joins, pair with DLP_DETERMINISTIC_ENCRYPT
--     and DLP_KEY_CHAIN using a regional Cloud KMS key in us-central1.)
SELECT
  customer_id,
  region,
  tier,
  `${PROJECT_ID}.${BQ_DATASET}.mask_email_keep_domain`(synthetic_email) AS masked_email,
  TO_HEX(SHA256(LOWER(TRIM(synthetic_email)))) AS deterministic_join_token,
  synthetic_label
FROM `${PROJECT_ID}.lakehouse_silver.customers`
ORDER BY customer_id
LIMIT 25;

-- 3. Audit attached Policy Tags across columns in `lakehouse_silver` (Break-It #8 verification)
SELECT
  table_name,
  field_path AS column_name,
  data_type,
  policy_tags AS attached_policy_tags
FROM `${PROJECT_ID}.lakehouse_silver.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`
WHERE table_name = 'customers'
ORDER BY field_path
LIMIT 50;
