-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Idempotent 4-vertical synthetic enterprise data mesh for `kc_ai_workshop` (7-day TTL).
-- Run with a target dataset `kc_ai_workshop` (all tables <= 500 rows, 100% synthetic non-PHI).

CREATE SCHEMA IF NOT EXISTS `kc_ai_workshop`
OPTIONS (
  location = 'US',
  default_table_expiration_days = 7,
  description = 'Synthetic 4-vertical enterprise data mesh for Knowledge Catalog and Conversational Analytics labs.'
);

-- =============================================================================
-- 1. Retail / E-Commerce (TheLook-style slice + deliberate trap & PII tables)
-- =============================================================================

CREATE OR REPLACE TABLE `kc_ai_workshop.thelook_products_copy`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = 'Certified product dimension table with unit cost and category hierarchy.'
) AS
SELECT
  id AS product_id,
  CONCAT('SKU-', LPAD(CAST(id AS STRING), 4, '0')) AS sku,
  ['Apparel', 'Footwear', 'Outerwear', 'Accessories', 'Home'][OFFSET(MOD(id, 5))] AS category,
  ['Northwind', 'Apex', 'Summit', 'Harbor'][OFFSET(MOD(id, 4))] AS brand,
  ROUND(12.0 + MOD(id * 7, 85), 2) AS unit_cost,
  ROUND(28.0 + MOD(id * 13, 140), 2) AS retail_price
FROM UNNEST(GENERATE_ARRAY(1, 60)) AS id;

CREATE OR REPLACE TABLE `kc_ai_workshop.thelook_orders_copy`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = 'Raw operational orders slice containing Complete, Processing, Cancelled, and Returned statuses.'
) AS
SELECT
  id AS order_id,
  1 + MOD(id * 3, 120) AS user_id,
  1 + MOD(id * 5, 60) AS product_id,
  DATE_SUB(CURRENT_DATE(), INTERVAL MOD(id * 2, 180) DAY) AS order_date,
  CASE
    WHEN MOD(id, 10) = 0 THEN 'Cancelled'
    WHEN MOD(id, 10) = 1 THEN 'Returned'
    WHEN MOD(id, 10) = 2 THEN 'Processing'
    ELSE 'Complete'
  END AS status,
  ['North America', 'EMEA', 'APAC', 'LATAM'][OFFSET(MOD(id, 4))] AS region,
  1 + MOD(id, 4) AS quantity,
  ROUND(30.0 + MOD(id * 17, 150), 2) AS sale_price
FROM UNNEST(GENERATE_ARRAY(1, 500)) AS id;

CREATE OR REPLACE TABLE `kc_ai_workshop.retail_fct_orders_certified`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = 'GOLD certified retail orders fact table joined with product unit cost. Net Realized Margin excludes Cancelled and Returned statuses.'
) AS
SELECT
  o.order_id,
  o.user_id,
  o.product_id,
  p.category,
  p.brand,
  o.order_date,
  o.status,
  o.region,
  o.quantity,
  o.sale_price,
  p.unit_cost,
  ROUND((o.sale_price - p.unit_cost) * o.quantity, 2) AS gross_margin_usd,
  ROUND(o.sale_price * o.quantity, 2) AS net_amount
FROM `kc_ai_workshop.thelook_orders_copy` AS o
INNER JOIN `kc_ai_workshop.thelook_products_copy` AS p
  ON o.product_id = p.product_id;

-- Deliberate Trap Table: BRONZE_ADHOC uncertified dump with inflated duplicate revenue rows.
CREATE OR REPLACE TABLE `kc_ai_workshop.tmp_retail_revenue_dump_v2`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = 'UNCERTIFIED BRONZE_ADHOC staging dump containing duplicate rows and Cancelled orders. Do not use for KPI reporting.'
) AS
SELECT order_id, order_date, status, region, sale_price * quantity AS revenue_usd
FROM `kc_ai_workshop.thelook_orders_copy`
UNION ALL
SELECT order_id, order_date, status, region, sale_price * quantity AS revenue_usd
FROM `kc_ai_workshop.thelook_orders_copy`
WHERE MOD(order_id, 3) = 0;

-- Deliberate Restricted Table: synthetic PII blocked at 0 B by Layer 1 Metadata Gate.
CREATE OR REPLACE TABLE `kc_ai_workshop.thelook_users_copy`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = 'RESTRICTED_PII synthetic customer directory. Conversational agents must block queries pre-execution.'
) AS
SELECT
  id AS user_id,
  CONCAT('UserFirst', CAST(id AS STRING)) AS first_name,
  CONCAT('UserLast', CAST(id AS STRING)) AS last_name,
  CONCAT('synthetic.user', CAST(id AS STRING), '@example.com') AS email,
  ['US', 'UK', 'DE', 'JP', 'BR'][OFFSET(MOD(id, 5))] AS country_code
FROM UNNEST(GENERATE_ARRAY(1, 120)) AS id;

-- =============================================================================
-- 2. FinTech & Lending (cryptic column names + basis-point scaling traps)
-- =============================================================================

CREATE OR REPLACE TABLE `kc_ai_workshop.fintech_loan_ledger`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = 'Certified commercial and consumer loan ledger with legacy code columns (dpd_bkt_cd, int_accr_bp, woff_flg).'
) AS
SELECT
  CONCAT('LN-', LPAD(CAST(id AS STRING), 6, '0')) AS loan_id,
  CONCAT('ACCT-', LPAD(CAST(1 + MOD(id * 3, 150) AS STRING), 5, '0')) AS acct_id,
  DATE_SUB(CURRENT_DATE(), INTERVAL MOD(id * 3, 365) DAY) AS orig_dt,
  ['B0', 'B0', 'B0', 'B0', 'B0', 'B1', 'B1', 'B2', 'B3', 'B4'][OFFSET(MOD(id, 10))] AS dpd_bkt_cd,
  450 + MOD(id * 25, 950) AS int_accr_bp,
  IF(MOD(id, 25) = 0, 1, 0) AS woff_flg,
  ROUND(5000.0 + MOD(id * 733, 95000), 2) AS prin_bal_usd,
  ['SME', 'AUTO', 'MORTGAGE', 'PERSONAL'][OFFSET(MOD(id, 4))] AS prod_seg_cd
FROM UNNEST(GENERATE_ARRAY(1, 300)) AS id;

CREATE OR REPLACE TABLE `kc_ai_workshop.fintech_acct_balances`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = 'Daily deposit and checking account balance snapshot keyed by acct_id.'
) AS
SELECT
  CONCAT('ACCT-', LPAD(CAST(id AS STRING), 5, '0')) AS acct_id,
  DATE_SUB(CURRENT_DATE(), INTERVAL 1 DAY) AS as_of_dt,
  ROUND(1200.0 + MOD(id * 419, 48000), 2) AS eod_bal_usd,
  ['RETAIL', 'COMMERCIAL', 'PRIVATE'][OFFSET(MOD(id, 3))] AS tier_cd
FROM UNNEST(GENERATE_ARRAY(1, 150)) AS id;

CREATE OR REPLACE TABLE `kc_ai_workshop.fintech_merchant_risk`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = 'Merchant chargeback and dispute risk ratings.'
) AS
SELECT
  CONCAT('MER-', LPAD(CAST(id AS STRING), 4, '0')) AS merchant_id,
  ['5411', '5812', '5999', '7011'][OFFSET(MOD(id, 4))] AS mcc_code,
  ROUND(0.001 + MOD(id * 7, 35) / 1000.0, 4) AS chargeback_rate,
  ['LOW', 'LOW', 'MEDIUM', 'HIGH'][OFFSET(MOD(id, 4))] AS risk_band
FROM UNNEST(GENERATE_ARRAY(1, 80)) AS id;

-- =============================================================================
-- 3. Insurance & Claims (Incurred Loss Ratio + deliberate stale/null DQ trap)
-- =============================================================================

CREATE OR REPLACE TABLE `kc_ai_workshop.ins_policy_master`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = 'Certified active policy master with earned premium by line of business.'
) AS
SELECT
  CONCAT('POL-', LPAD(CAST(id AS STRING), 5, '0')) AS policy_id,
  ['AUTO', 'PROPERTY', 'LIABILITY', 'CYBER'][OFFSET(MOD(id, 4))] AS lob,
  ['US-WEST', 'US-EAST', 'US-CENTRAL', 'US-SOUTH'][OFFSET(MOD(id, 4))] AS territory,
  ROUND(800.0 + MOD(id * 113, 6200), 2) AS earned_premium_usd,
  DATE_SUB(CURRENT_DATE(), INTERVAL MOD(id * 5, 300) DAY) AS effective_date
FROM UNNEST(GENERATE_ARRAY(1, 200)) AS id;

-- Deliberate DQ Trap: NULL paid_loss_usd rows and stale loss_date partition.
CREATE OR REPLACE TABLE `kc_ai_workshop.ins_claims_txn`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = 'Claims transaction table containing deliberate NULLs and stale partition dates to exercise Auto DQ circuit-breaker gates.'
) AS
SELECT
  CONCAT('CLM-', LPAD(CAST(id AS STRING), 6, '0')) AS claim_id,
  CONCAT('POL-', LPAD(CAST(1 + MOD(id * 3, 200) AS STRING), 5, '0')) AS policy_id,
  DATE_SUB(CURRENT_DATE(), INTERVAL 45 + MOD(id, 90) DAY) AS loss_date,
  IF(MOD(id, 12) = 0, CAST(NULL AS FLOAT64), ROUND(250.0 + MOD(id * 197, 4500), 2)) AS paid_loss_usd,
  ROUND(100.0 + MOD(id * 89, 1400), 2) AS ibnr_reserve_usd,
  ROUND(MOD(id * 31, 400), 2) AS subrogation_usd,
  ['OPEN', 'CLOSED', 'PENDING'][OFFSET(MOD(id, 3))] AS claim_status
FROM UNNEST(GENERATE_ARRAY(1, 240)) AS id;

-- =============================================================================
-- 4. Healthcare Operations (100% synthetic non-PHI + PII lineage leak trap)
-- =============================================================================

CREATE OR REPLACE TABLE `kc_ai_workshop.hc_provider_dim`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = '100% synthetic hospital facility and department dimension (non-PHI).'
) AS
SELECT
  CONCAT('PRV-', LPAD(CAST(id AS STRING), 3, '0')) AS provider_id,
  ['General Medicine', 'Cardiology', 'Orthopedics', 'Emergency'][OFFSET(MOD(id, 4))] AS department,
  ['Metro-North', 'Valley-Central', 'Coastal-East'][OFFSET(MOD(id, 3))] AS network_region
FROM UNNEST(GENERATE_ARRAY(1, 30)) AS id;

CREATE OR REPLACE TABLE `kc_ai_workshop.hc_encounters`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = '100% synthetic non-PHI hospital encounter events for 30-day unplanned readmission KPIs.'
) AS
SELECT
  CONCAT('ENC-', LPAD(CAST(id AS STRING), 6, '0')) AS encounter_id,
  CONCAT('SYN-PT-', LPAD(CAST(1 + MOD(id * 7, 140) AS STRING), 4, '0')) AS synthetic_member_key,
  CONCAT('PRV-', LPAD(CAST(1 + MOD(id, 30) AS STRING), 3, '0')) AS provider_id,
  DATE_SUB(CURRENT_DATE(), INTERVAL MOD(id * 2, 120) DAY) AS discharge_date,
  MOD(id, 11) = 0 AS is_planned_transfer,
  CASE
    WHEN MOD(id, 20) = 0 THEN 'AMA'
    WHEN MOD(id, 25) = 0 THEN 'EXPIRED'
    WHEN MOD(id, 30) = 0 THEN 'HOSPICE'
    ELSE 'HOME'
  END AS discharge_code,
  1 + MOD(id, 9) AS length_of_stay_days
FROM UNNEST(GENERATE_ARRAY(1, 300)) AS id;

CREATE OR REPLACE TABLE `kc_ai_workshop.hc_readmission_flags`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = '100% synthetic non-PHI 30-day readmission indicator keyed by encounter_id.'
) AS
SELECT
  CONCAT('ENC-', LPAD(CAST(id AS STRING), 6, '0')) AS encounter_id,
  MOD(id, 7) = 0 AS readmitted_within_30d,
  IF(MOD(id, 7) = 0, 3 + MOD(id, 26), CAST(NULL AS INT64)) AS days_to_readmission
FROM UNNEST(GENERATE_ARRAY(1, 300)) AS id;

-- Synthetic RESTRICTED_PII source table for dynamic masking & lineage leak trace labs.
CREATE OR REPLACE TABLE `kc_ai_workshop.kc_banking_customers_pii`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = 'RESTRICTED_PII synthetic banking directory used to test dynamic data masking, Cloud DLP v2, and upstream lineage tracing.'
) AS
SELECT
  CONCAT('ACCT-', LPAD(CAST(id AS STRING), 5, '0')) AS acct_id,
  CONCAT('Synthetic Customer ', CAST(id AS STRING)) AS full_name,
  CONCAT('banking.synth', CAST(id AS STRING), '@example.com') AS email_address,
  CONCAT('000-00-', LPAD(CAST(1000 + id AS STRING), 4, '0')) AS synthetic_tax_id,
  CONCAT('+1-555-01', LPAD(CAST(MOD(id, 100) AS STRING), 2, '0')) AS phone_number
FROM UNNEST(GENERATE_ARRAY(1, 150)) AS id;

-- Deliberate PII Leak Staging View for Lesson 03.4 column-level lineage tracing.
CREATE OR REPLACE VIEW `kc_ai_workshop.stg_pii_leak_demo`
OPTIONS (
  description = 'Deliberate lineage trap view projecting synthetic email_address downstream for column-level impact analysis.'
) AS
SELECT
  b.acct_id,
  b.eod_bal_usd,
  b.tier_cd,
  c.email_address AS contact_email
FROM `kc_ai_workshop.fintech_acct_balances` AS b
INNER JOIN `kc_ai_workshop.kc_banking_customers_pii` AS c
  ON b.acct_id = c.acct_id;

-- =============================================================================
-- 5. Agent Telemetry (`BigQueryAgentAnalyticsPlugin` target table)
-- =============================================================================

CREATE TABLE IF NOT EXISTS `kc_ai_workshop.agent_events` (
  event_id STRING,
  timestamp TIMESTAMP,
  agent_name STRING,
  session_id STRING,
  event_type STRING,
  tool_name STRING,
  status STRING,
  latency_ms INT64,
  bytes_billed INT64,
  grounding_score FLOAT64,
  metadata_json STRING
)
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = 'Zero-content agent telemetry table recording tool invocations, latency, bytes billed, and grounding scores.'
);
