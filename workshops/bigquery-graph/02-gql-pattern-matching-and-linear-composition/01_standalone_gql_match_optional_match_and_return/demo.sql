-- ============================================================================
-- Sub-Module 02.1: MATCH, OPTIONAL MATCH & Comma-Joined Equijoins
-- ============================================================================

-- 1. Combine Mandatory `MATCH` with `OPTIONAL MATCH` for Merchant Activity
GRAPH `bq_graph_workshop.FinGraph`
MATCH (p:Person)-[:Owns]->(a:Account)
OPTIONAL MATCH (a)-[pm:PaidMerchant]->(m:Merchant)
RETURN DISTINCT
  p.full_name AS owner_name,
  p.risk_tier AS risk_tier,
  a.account_id AS account_id,
  COALESCE(m.merchant_name, 'NONE') AS merchant_paid,
  COALESCE(pm.amount, 0.0) AS merchant_payment_usd
ORDER BY merchant_payment_usd DESC, owner_name;

-- 2. Comma-Separated Equijoin Detecting High-Risk Owners Using Emulator Devices
GRAPH `bq_graph_workshop.FinGraph`
MATCH (p:Person {risk_tier: 'High'})-[:Owns]->(a:Account),
      (p)-[:UsesDevice]->(d:Device {is_emulator: TRUE})
RETURN
  p.full_name AS suspect_name,
  a.account_id AS controlled_account,
  a.bank_name AS bank_name,
  d.device_id AS emulator_device_id,
  d.device_fingerprint AS tor_fingerprint;
