-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.3 [LIVE-CORE]: Hybrid Enterprise Medallion & Analytical Modeling Patterns
-- Co-located in writable ${BQ_REGION} (default us-central1). Inspired by TPC-DS (tpc_ds_1g)
-- star-schema concepts without cross-location joins against US public datasets.

-- 1. Silver Data Vault 2.0: Hub (business key + SHA256 hash key) & Satellite (attributes).
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.lakehouse_silver.l033_hub_customer` (
  customer_hk BYTES NOT NULL,
  customer_id STRING NOT NULL,
  load_ts TIMESTAMP NOT NULL,
  record_source STRING NOT NULL
)
CLUSTER BY customer_id
OPTIONS (
  description = 'Data Vault 2.0 Customer Hub (business key isolated from descriptive attributes)'
);

CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.lakehouse_silver.l033_sat_customer_tier` (
  customer_hk BYTES NOT NULL,
  tier STRING NOT NULL,
  region STRING NOT NULL,
  valid_period RANGE<DATE> NOT NULL,
  record_source STRING NOT NULL
)
CLUSTER BY region, tier
OPTIONS (
  description = 'Data Vault 2.0 Satellite combining hash keys with native RANGE<DATE> SCD2'
);

INSERT INTO `${PROJECT_ID}.lakehouse_silver.l033_hub_customer`
  (customer_hk, customer_id, load_ts, record_source)
VALUES
  (SHA256('CUST-301'), 'CUST-301', TIMESTAMP '2026-06-01 00:00:00+00', 'erp_orders'),
  (SHA256('CUST-302'), 'CUST-302', TIMESTAMP '2026-06-01 00:00:00+00', 'erp_orders');

INSERT INTO `${PROJECT_ID}.lakehouse_silver.l033_sat_customer_tier`
  (customer_hk, tier, region, valid_period, record_source)
VALUES
  (SHA256('CUST-301'), 'STANDARD', 'us-central1', RANGE(DATE '2025-01-01', DATE '2026-03-01'), 'crm_v1'),
  (SHA256('CUST-301'), 'ENTERPRISE', 'us-central1', RANGE(DATE '2026-03-01', DATE '2027-01-01'), 'crm_v2'),
  (SHA256('CUST-302'), 'PLUS', 'us-east1', RANGE(DATE '2025-06-01', DATE '2027-01-01'), 'crm_v2');

-- 2. Gold Kimball Star Schema (conformed dims + fact, modeled after tpc_ds_1g store_sales).
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.lakehouse_gold.l033_dim_date` (
  date_sk INT64 NOT NULL,
  cal_date DATE NOT NULL,
  fiscal_quarter STRING NOT NULL,
  is_weekend BOOL NOT NULL
)
OPTIONS (description = 'Gold Kimball conformed date dimension');

CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.lakehouse_gold.l033_dim_item` (
  item_sk INT64 NOT NULL,
  item_id STRING NOT NULL,
  category STRING NOT NULL,
  unit_price_usd NUMERIC NOT NULL
)
OPTIONS (description = 'Gold Kimball conformed item dimension');

CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.lakehouse_gold.l033_fact_store_sales` (
  sale_id STRING NOT NULL,
  date_sk INT64 NOT NULL,
  item_sk INT64 NOT NULL,
  customer_id STRING NOT NULL,
  quantity INT64 NOT NULL,
  net_paid_usd NUMERIC NOT NULL,
  sale_date DATE NOT NULL
)
PARTITION BY sale_date
CLUSTER BY customer_id, item_sk
OPTIONS (description = 'Gold Kimball store sales fact table (co-located us-central1)');

INSERT INTO `${PROJECT_ID}.lakehouse_gold.l033_dim_date` (date_sk, cal_date, fiscal_quarter, is_weekend)
VALUES
  (20260215, DATE '2026-02-15', 'FY26-Q1', TRUE),
  (20260601, DATE '2026-06-01', 'FY26-Q2', FALSE);

INSERT INTO `${PROJECT_ID}.lakehouse_gold.l033_dim_item` (item_sk, item_id, category, unit_price_usd)
VALUES
  (10, 'SKU-CLOUD-01', 'analytics', NUMERIC '120.00'),
  (20, 'SKU-DATA-02', 'storage', NUMERIC '75.00');

INSERT INTO `${PROJECT_ID}.lakehouse_gold.l033_fact_store_sales`
  (sale_id, date_sk, item_sk, customer_id, quantity, net_paid_usd, sale_date)
VALUES
  ('SALE-1', 20260215, 10, 'CUST-301', 2, NUMERIC '240.00', DATE '2026-02-15'),
  ('SALE-2', 20260601, 20, 'CUST-301', 3, NUMERIC '225.00', DATE '2026-06-01'),
  ('SALE-3', 20260601, 10, 'CUST-302', 1, NUMERIC '120.00', DATE '2026-06-01');

-- 3. Gold One Big Table (OBT) with nested ARRAY<STRUCT> eliminating runtime joins for BI/ML.
CREATE OR REPLACE TABLE `${PROJECT_ID}.lakehouse_gold.l033_obt_customer_sales`
PARTITION BY sale_date
CLUSTER BY customer_tier_at_sale, region
OPTIONS (
  description = 'Certified Gold OBT Data Product uniting Star Schema with temporal SCD2 tier'
)
AS
SELECT
  f.sale_date,
  d.fiscal_quarter,
  f.customer_id,
  s.tier AS customer_tier_at_sale,
  s.region,
  COUNT(*) AS line_count,
  SUM(f.net_paid_usd) AS total_net_paid_usd,
  ARRAY_AGG(
    STRUCT(f.sale_id, i.item_id, i.category, f.quantity, f.net_paid_usd)
    ORDER BY f.sale_id
  ) AS line_items
FROM `${PROJECT_ID}.lakehouse_gold.l033_fact_store_sales` AS f
INNER JOIN `${PROJECT_ID}.lakehouse_gold.l033_dim_date` AS d
  ON f.date_sk = d.date_sk
INNER JOIN `${PROJECT_ID}.lakehouse_gold.l033_dim_item` AS i
  ON f.item_sk = i.item_sk
INNER JOIN `${PROJECT_ID}.lakehouse_silver.l033_hub_customer` AS h
  ON f.customer_id = h.customer_id
INNER JOIN `${PROJECT_ID}.lakehouse_silver.l033_sat_customer_tier` AS s
  ON h.customer_hk = s.customer_hk
  AND RANGE_CONTAINS(s.valid_period, f.sale_date)
GROUP BY f.sale_date, d.fiscal_quarter, f.customer_id, s.tier, s.region;

-- 4. Query certified Gold OBT (1 table -> 10 MiB floor instead of 50 MiB across 5 tiny tables).
SELECT
  sale_date,
  fiscal_quarter,
  customer_id,
  customer_tier_at_sale,
  region,
  line_count,
  total_net_paid_usd
FROM `${PROJECT_ID}.lakehouse_gold.l033_obt_customer_sales`
ORDER BY sale_date, customer_id;
