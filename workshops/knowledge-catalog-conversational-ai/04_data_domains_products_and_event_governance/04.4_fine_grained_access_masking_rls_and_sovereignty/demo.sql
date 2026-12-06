-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 04.4: Fine-grained Row-Level Security (RLS) and dynamic masking reference patterns.
-- Note: Policy Tags & BigQuery DataPolicies are explicitly exempt from the 2026-06-01
-- Data Catalog deprecation. Replace example Google Group emails before applying live.

-- 1. Always create an explicit full-access steward policy alongside restricted RLS policies
--    so ETL pipelines, Auto DQ scans, and stewards do not silently receive 0 rows.
CREATE OR REPLACE ROW ACCESS POLICY retail_stewards_full_access
ON `kc_ai_workshop.retail_fct_orders_certified`
GRANT TO ('group:retail-data-stewards@example.com')
FILTER USING (TRUE);

CREATE OR REPLACE ROW ACCESS POLICY retail_emea_regional_access
ON `kc_ai_workshop.retail_fct_orders_certified`
GRANT TO ('group:emea-retail-analysts@example.com')
FILTER USING (region = 'EMEA');

-- 2. Territory-scoped Row-Level Security on certified insurance policy master.
CREATE OR REPLACE ROW ACCESS POLICY ins_us_west_territory_access
ON `kc_ai_workshop.ins_policy_master`
GRANT TO ('group:ins-west-underwriters@example.com')
FILTER USING (territory = 'US-WEST');

-- 3. Sandbox-friendly authorized-view masking pattern over `kc_banking_customers_pii`.
--    In production, attach native BigQuery Policy Tags + DataPolicies directly to the base table
--    (EMAIL_MASK, LAST_FOUR_CHARACTERS, FIRST_FOUR_CHARACTERS, DEFAULT_MASKING_VALUE)
--    so direct table queries are masked regardless of view usage.
CREATE OR REPLACE VIEW `kc_ai_workshop.v_banking_customers_masked`
OPTIONS (
  description = 'Masked projection illustrating EMAIL_MASK, LAST_FOUR_CHARACTERS, and pseudonymous SHA256.'
) AS
SELECT
  acct_id,
  '' AS full_name_masked,
  REGEXP_REPLACE(email_address, r'^[^@]+', 'XXXXX') AS email_address_masked,
  CONCAT('XXXXXXX', RIGHT(synthetic_tax_id, 4)) AS synthetic_tax_id_last4,
  CONCAT(LEFT(phone_number, 4), 'XXXXXXX') AS phone_number_first4,
  TO_HEX(SHA256(email_address)) AS email_sha256_join_key
FROM `kc_ai_workshop.kc_banking_customers_pii`;

-- 4. Safe aggregate verification (zero raw PII projected).
SELECT
  COUNT(*) AS masked_row_count,
  COUNTIF(STARTS_WITH(email_address_masked, 'XXXXX@')) AS emails_masked_count,
  COUNTIF(STARTS_WITH(synthetic_tax_id_last4, 'XXXXXXX')) AS tax_ids_masked_count
FROM `kc_ai_workshop.v_banking_customers_masked`;

-- 5. Idempotent cleanup pattern for temporary workshop row-access policies.
DROP ROW ACCESS POLICY IF EXISTS retail_emea_regional_access
ON `kc_ai_workshop.retail_fct_orders_certified`;

DROP ROW ACCESS POLICY IF EXISTS retail_stewards_full_access
ON `kc_ai_workshop.retail_fct_orders_certified`;

DROP ROW ACCESS POLICY IF EXISTS ins_us_west_territory_access
ON `kc_ai_workshop.ins_policy_master`;
