-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.4 [LIVE-CORE]: Data Clean Room Differential Privacy View & Explicit Clamping
-- Writable location: ${BQ_REGION} (default us-central1).
-- Note: BigQuery differential privacy disallows NUMERIC/BIGNUMERIC arguments, so
-- order_amount_usd uses FLOAT64.

-- 1. Synthetic partner-collaboration source table (zero real PII).
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.lakehouse_gold.l034_partner_transactions` (
  tx_id STRING NOT NULL,
  customer_id STRING NOT NULL,
  campaign_id STRING NOT NULL,
  region STRING NOT NULL,
  order_amount_usd FLOAT64 NOT NULL,
  tx_date DATE NOT NULL
)
PARTITION BY tx_date
CLUSTER BY region, campaign_id
OPTIONS (
  description = 'Lesson 03.4 synthetic transactions for Data Clean Room Differential Privacy'
);

-- Seed 40 synthetic customer records across two campaigns so DP thresholding demonstrates cleanly.
INSERT INTO `${PROJECT_ID}.lakehouse_gold.l034_partner_transactions`
  (tx_id, customer_id, campaign_id, region, order_amount_usd, tx_date)
SELECT
  CONCAT('TX-', CAST(n AS STRING)) AS tx_id,
  CONCAT('CUST-', CAST(n AS STRING)) AS customer_id,
  IF(MOD(n, 2) = 0, 'CAMP-ALPHA', 'CAMP-BETA') AS campaign_id,
  IF(MOD(n, 3) = 0, 'us-east1', 'us-central1') AS region,
  ROUND(40.0 + MOD(n * 19, 260), 2) AS order_amount_usd,
  DATE '2026-06-01' AS tx_date
FROM UNNEST(GENERATE_ARRAY(1, 40)) AS n;

-- 2. Break-It #6 Remediation: Data Clean Room view with differential_privacy_policy
--    and join_restriction_policy (cumulative epsilon_budget & delta_budget enforced).
CREATE OR REPLACE VIEW `${PROJECT_ID}.lakehouse_gold.l034_dcr_campaign_dp_v`
OPTIONS (
  description = 'Data Clean Room view enforcing differential privacy and cumulative budget caps',
  privacy_policy = '''{
    "differential_privacy_policy": {
      "privacy_unit_column": "customer_id",
      "max_epsilon_per_query": 2.0,
      "epsilon_budget": 10.0,
      "delta_per_query": 0.0001,
      "delta_budget": 0.001,
      "max_groups_contributed": 2
    },
    "join_restriction_policy": {
      "join_condition": "JOIN_ANY",
      "join_allowed_columns": ["campaign_id"]
    }
  }'''
)
AS
SELECT
  customer_id,
  campaign_id,
  region,
  order_amount_usd,
  tx_date
FROM `${PROJECT_ID}.lakehouse_gold.l034_partner_transactions`;

-- 3. Explicit-clamping SELECT WITH DIFFERENTIAL_PRIVACY query (avoids implicit clamping noise).
--    Note: Uses max_groups_contributed (not kappa) and single privacy_unit_column.
SELECT WITH DIFFERENTIAL_PRIVACY
  OPTIONS (
    epsilon = 2.0,
    delta = 0.0001,
    max_groups_contributed = 2,
    privacy_unit_column = customer_id
  )
  campaign_id,
  COUNT(*) AS noisy_tx_count,
  AVG(order_amount_usd, contribution_bounds_per_group => (0, 500)) AS noisy_avg_order_usd,
  SUM(order_amount_usd, contribution_bounds_per_group => (0, 500)) AS noisy_total_usd
FROM `${PROJECT_ID}.lakehouse_gold.l034_partner_transactions`
GROUP BY campaign_id;
