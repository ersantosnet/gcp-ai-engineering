-- ============================================================================
-- BigQuery Graph Workshop (`bq_graph_workshop`) — Schema, Tables & Property Graphs
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS `bq_graph_workshop`
OPTIONS (location = 'US');

-- ----------------------------------------------------------------------------
-- 1. FinGraph Tables (FinTech Anti-Money Laundering & Device Fraud Ring Graph)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE `bq_graph_workshop.persons` (
  person_id STRING NOT NULL,
  full_name STRING,
  risk_tier STRING,
  country STRING,
  PRIMARY KEY (person_id) NOT ENFORCED
);

INSERT INTO `bq_graph_workshop.persons` (person_id, full_name, risk_tier, country) VALUES
  ('P001', 'Alice Vance', 'Low', 'US'),
  ('P002', 'Viktor Krum', 'High', 'CY'),
  ('P003', 'Elena Rostova', 'High', 'CH'),
  ('P004', 'Marcus Chen', 'Medium', 'SG'),
  ('P005', 'Sofia Rossi', 'Low', 'IT');

CREATE OR REPLACE TABLE `bq_graph_workshop.accounts` (
  account_id STRING NOT NULL,
  bank_name STRING,
  is_frozen BOOL,
  balance_usd FLOAT64,
  create_date DATE,
  PRIMARY KEY (account_id) NOT ENFORCED
);

INSERT INTO `bq_graph_workshop.accounts` (account_id, bank_name, is_frozen, balance_usd, create_date) VALUES
  ('A101', 'Apex National', FALSE, 45000.0, DATE '2023-02-10'),
  ('A102', 'Offshore Trust Ltd', TRUE, 980000.0, DATE '2024-01-15'),
  ('A103', 'Alpine Private Bank', FALSE, 610000.0, DATE '2024-03-22'),
  ('A104', 'Pacific Rim Clearing', FALSE, 320000.0, DATE '2024-06-05'),
  ('A105', 'Mediterranean Commercial', FALSE, 85000.0, DATE '2023-09-12');

CREATE OR REPLACE TABLE `bq_graph_workshop.devices` (
  device_id STRING NOT NULL,
  device_fingerprint STRING,
  os_family STRING,
  is_emulator BOOL,
  PRIMARY KEY (device_id) NOT ENFORCED
);

INSERT INTO `bq_graph_workshop.devices` (device_id, device_fingerprint, os_family, is_emulator) VALUES
  ('D901', 'fp_ios_881a', 'iOS', FALSE),
  ('D902', 'fp_linux_tor_992x', 'Linux', TRUE),
  ('D903', 'fp_android_441c', 'Android', FALSE);

CREATE OR REPLACE TABLE `bq_graph_workshop.merchants` (
  merchant_id STRING NOT NULL,
  merchant_name STRING,
  mcc_category STRING,
  PRIMARY KEY (merchant_id) NOT ENFORCED
);

INSERT INTO `bq_graph_workshop.merchants` (merchant_id, merchant_name, mcc_category) VALUES
  ('M501', 'Global Bullion Exchange', 'Precious Metals'),
  ('M502', 'Cloud Compute Direct', 'SaaS');

CREATE OR REPLACE TABLE `bq_graph_workshop.person_owns_account` (
  ownership_id STRING NOT NULL,
  person_id STRING NOT NULL,
  account_id STRING NOT NULL,
  role_type STRING,
  PRIMARY KEY (ownership_id) NOT ENFORCED
);

INSERT INTO `bq_graph_workshop.person_owns_account` VALUES
  ('OWN1', 'P001', 'A101', 'Primary'),
  ('OWN2', 'P002', 'A102', 'BeneficialOwner'),
  ('OWN3', 'P003', 'A103', 'Signatory'),
  ('OWN4', 'P004', 'A104', 'Primary'),
  ('OWN5', 'P005', 'A105', 'Primary');

CREATE OR REPLACE TABLE `bq_graph_workshop.account_transfers` (
  transfer_id STRING NOT NULL,
  src_account_id STRING NOT NULL,
  dst_account_id STRING NOT NULL,
  amount FLOAT64,
  fee_cost FLOAT64,
  transfer_ts TIMESTAMP,
  channel STRING,
  PRIMARY KEY (transfer_id) NOT ENFORCED
);

INSERT INTO `bq_graph_workshop.account_transfers` VALUES
  ('TX1001', 'A101', 'A102', 125000.0, 25.0, TIMESTAMP '2025-02-01 09:15:00+00', 'SWIFT'),
  ('TX1002', 'A102', 'A103', 120000.0, 15.0, TIMESTAMP '2025-02-01 10:02:00+00', 'CRYPTO_BRIDGE'),
  ('TX1003', 'A103', 'A104', 118000.0, 10.0, TIMESTAMP '2025-02-01 11:45:00+00', 'SWIFT'),
  ('TX1004', 'A104', 'A101', 115000.0, 20.0, TIMESTAMP '2025-02-01 14:30:00+00', 'WIRE'),
  ('TX1005', 'A102', 'A104', 50000.0, 95.0, TIMESTAMP '2025-02-02 08:00:00+00', 'INSTANT'),
  ('TX1006', 'A104', 'A105', 22000.0, 12.0, TIMESTAMP '2025-02-03 16:20:00+00', 'WIRE');

CREATE OR REPLACE TABLE `bq_graph_workshop.person_uses_device` (
  usage_id STRING NOT NULL,
  person_id STRING NOT NULL,
  device_id STRING NOT NULL,
  last_seen_ip STRING,
  PRIMARY KEY (usage_id) NOT ENFORCED
);

INSERT INTO `bq_graph_workshop.person_uses_device` VALUES
  ('UD1', 'P001', 'D901', '198.51.100.12'),
  ('UD2', 'P002', 'D902', '185.220.101.7'),
  ('UD3', 'P003', 'D902', '185.220.101.7'),
  ('UD4', 'P004', 'D903', '203.0.113.50');

CREATE OR REPLACE TABLE `bq_graph_workshop.account_paid_merchant` (
  payment_id STRING NOT NULL,
  account_id STRING NOT NULL,
  merchant_id STRING NOT NULL,
  amount FLOAT64,
  PRIMARY KEY (payment_id) NOT ENFORCED
);

INSERT INTO `bq_graph_workshop.account_paid_merchant` VALUES
  ('PM1', 'A103', 'M501', 95000.0),
  ('PM2', 'A105', 'M502', 1800.0);

-- Define Property Graph 1: FinGraph (Explicitly Scoped Properties & Safe Aliases)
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
      PROPERTIES (transfer_id, amount, fee_cost, transfer_ts, channel),
    `bq_graph_workshop.person_uses_device` AS UsesDevice
      KEY (usage_id)
      SOURCE KEY (person_id) REFERENCES Person (person_id)
      DESTINATION KEY (device_id) REFERENCES Device (device_id)
      LABEL UsesDevice
      PROPERTIES (usage_id, last_seen_ip),
    `bq_graph_workshop.account_paid_merchant` AS PaidMerchant
      KEY (payment_id)
      SOURCE KEY (account_id) REFERENCES Account (account_id)
      DESTINATION KEY (merchant_id) REFERENCES Merchant (merchant_id)
      LABEL PaidMerchant
      PROPERTIES (payment_id, amount)
  );

-- ----------------------------------------------------------------------------
-- 2. CommerceGraph Tables (Customer-Product-Supplier Knowledge Graph for GraphRAG)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE `bq_graph_workshop.products_catalog_graph` (
  product_id STRING NOT NULL,
  product_name STRING,
  category STRING,
  spec_summary STRING,
  description_embedding ARRAY<FLOAT64>,
  PRIMARY KEY (product_id) NOT ENFORCED
);

INSERT INTO `bq_graph_workshop.products_catalog_graph` VALUES
  ('SKU01', 'Cryo-Shield Thermal Valve', 'Industrial Cryogenics', 'Rated to -196C liquid nitrogen cryogenic pressure containment with dual viton seals.', [0.88, 0.12, -0.05, 0.44]),
  ('SKU02', 'Sub-Zero Cryogenic Regulator', 'Industrial Cryogenics', 'High-flow cryogenic manifold regulator for liquid oxygen and nitrogen pipelines.', [0.85, 0.15, -0.02, 0.41]),
  ('SKU03', 'Solaris Inverter 50kW', 'Renewable Energy', 'Three-phase grid-tied solar micro-inverter with MPPT tracking.', [-0.40, 0.78, 0.33, -0.10]);

CREATE OR REPLACE TABLE `bq_graph_workshop.suppliers` (
  supplier_id STRING NOT NULL,
  supplier_name STRING,
  iso_certified BOOL,
  region STRING,
  PRIMARY KEY (supplier_id) NOT ENFORCED
);

INSERT INTO `bq_graph_workshop.suppliers` VALUES
  ('SUP01', 'Nordic CryoTech GmbH', TRUE, 'EU'),
  ('SUP02', 'Helios Power Systems', TRUE, 'NA');

CREATE OR REPLACE TABLE `bq_graph_workshop.product_supplied_by` (
  supply_link_id STRING NOT NULL,
  product_id STRING NOT NULL,
  supplier_id STRING NOT NULL,
  lead_time_days INT64,
  PRIMARY KEY (supply_link_id) NOT ENFORCED
);

INSERT INTO `bq_graph_workshop.product_supplied_by` VALUES
  ('SL1', 'SKU01', 'SUP01', 14),
  ('SL2', 'SKU02', 'SUP01', 21),
  ('SL3', 'SKU03', 'SUP02', 7);

CREATE OR REPLACE PROPERTY GRAPH `bq_graph_workshop.CommerceGraph`
  NODE TABLES (
    `bq_graph_workshop.products_catalog_graph` AS Product
      KEY (product_id)
      LABEL Product
      PROPERTIES (product_id, product_name, category, spec_summary),
    `bq_graph_workshop.suppliers` AS Supplier
      KEY (supplier_id)
      LABEL Supplier
      PROPERTIES (supplier_id, supplier_name, iso_certified, region)
  )
  EDGE TABLES (
    `bq_graph_workshop.product_supplied_by` AS SuppliedBy
      KEY (supply_link_id)
      SOURCE KEY (product_id) REFERENCES Product (product_id)
      DESTINATION KEY (supplier_id) REFERENCES Supplier (supplier_id)
      LABEL SuppliedBy
      PROPERTIES (supply_link_id, lead_time_days)
  );

-- ----------------------------------------------------------------------------
-- 3. OrgHierarchyGraph (Strict Tree Semantic Graph with MEASUREs for GRAPH_EXPAND)
-- ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE `bq_graph_workshop.org_departments` (
  dept_id STRING NOT NULL,
  dept_name STRING,
  allocated_budget_usd FLOAT64,
  PRIMARY KEY (dept_id) NOT ENFORCED
);

INSERT INTO `bq_graph_workshop.org_departments` VALUES
  ('DEPT_AI', 'Enterprise AI & Data Division', 5000000.0);

CREATE OR REPLACE TABLE `bq_graph_workshop.org_teams` (
  team_id STRING NOT NULL,
  parent_dept_id STRING NOT NULL,
  team_name STRING,
  headcount INT64,
  cloud_spend_usd FLOAT64,
  PRIMARY KEY (team_id) NOT ENFORCED
);

INSERT INTO `bq_graph_workshop.org_teams` VALUES
  ('TEAM_GRAPH', 'DEPT_AI', 'Knowledge Graph & GQL Engineering', 18, 420000.0),
  ('TEAM_RAG', 'DEPT_AI', 'Vector Search & GenAI Platform', 24, 680000.0),
  ('TEAM_MLOPS', 'DEPT_AI', 'Vertex AI & BQML Operations', 15, 310000.0);

CREATE OR REPLACE PROPERTY GRAPH `bq_graph_workshop.OrgHierarchyGraph`
  NODE TABLES (
    `bq_graph_workshop.org_departments` AS Department
      KEY (dept_id)
      DEFAULT LABEL OPTIONS (description = "Root corporate division node")
      PROPERTIES (
        dept_id,
        dept_name OPTIONS (description = "Department display name", synonyms = ["division", "org_unit"]),
        allocated_budget_usd,
        MEASURE(SUM(allocated_budget_usd)) AS total_division_budget_usd OPTIONS (description = "Grain-locked division budget measure")
      ),
    `bq_graph_workshop.org_teams` AS Team
      KEY (team_id)
      DEFAULT LABEL OPTIONS (description = "Engineering team under a division")
      PROPERTIES (
        team_id,
        team_name,
        headcount,
        cloud_spend_usd,
        MEASURE(SUM(headcount)) AS total_team_headcount,
        MEASURE(SUM(cloud_spend_usd)) AS total_team_cloud_spend_usd
      )
  )
  EDGE TABLES (
    `bq_graph_workshop.org_teams` AS HasTeam
      KEY (team_id)
      SOURCE KEY (parent_dept_id) REFERENCES Department (dept_id)
      DESTINATION KEY (team_id) REFERENCES Team (team_id)
      LABEL HasTeam
      NO PROPERTIES
  );
