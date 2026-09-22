-- ============================================================================
-- Sub-Module 01.2: Production `CREATE PROPERTY GRAPH` DDL with Scoped Properties
-- ============================================================================

-- 1. Create or Replace `FinGraph` with Safe Aliases & Scoped Properties
CREATE OR REPLACE PROPERTY GRAPH `bq_graph_workshop.FinGraph`
  NODE TABLES (
    `bq_graph_workshop.persons` AS Person
      KEY (person_id)
      LABEL Person
      PROPERTIES (person_id, full_name, risk_tier, country),
    `bq_graph_workshop.accounts` AS Account
      KEY (account_id)
      LABEL Account
      PROPERTIES (account_id, bank_name, is_frozen, balance_usd, create_date),
    `bq_graph_workshop.devices` AS Device
      KEY (device_id)
      LABEL Device
      PROPERTIES (device_id, device_fingerprint, os_family, is_emulator),
    `bq_graph_workshop.merchants` AS Merchant
      KEY (merchant_id)
      LABEL Merchant
      PROPERTIES (merchant_id, merchant_name, mcc_category)
  )
  EDGE TABLES (
    `bq_graph_workshop.person_owns_account` AS Owns
      KEY (ownership_id)
      SOURCE KEY (person_id) REFERENCES Person (person_id)
      DESTINATION KEY (account_id) REFERENCES Account (account_id)
      LABEL Owns
      PROPERTIES (ownership_id, role_type),
    `bq_graph_workshop.account_transfers` AS Transfers
      KEY (transfer_id)
      SOURCE KEY (src_account_id) REFERENCES Account (account_id)
      DESTINATION KEY (dst_account_id) REFERENCES Account (account_id)
      LABEL Transfers
      PROPERTIES (transfer_id, amount, fee_cost, transfer_ts, channel)
  );

-- 2. Verify Exposed Scoped Properties via Standalone GQL
GRAPH `bq_graph_workshop.FinGraph`
MATCH (p:Person)-[o:Owns]->(a:Account)
RETURN p.full_name, o.role_type, a.account_id, a.bank_name
ORDER BY p.full_name;
