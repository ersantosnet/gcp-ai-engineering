-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Seed DDL and synthetic zero-PII DML for `workshops/gcp-lakehouse-architecture/`.
-- All writable resources are co-located in `${BQ_REGION}` (default `us-central1`).
-- Read-only Borderless Lakehouse public datasets reside in `US` and are never joined
-- directly across locations against these writable regional tables.

CREATE SCHEMA IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}`
OPTIONS (
  location = '${BQ_REGION}',
  description = 'Primary writable workshop schema for Google Cloud Lakehouse Architecture'
);

CREATE SCHEMA IF NOT EXISTS `${PROJECT_ID}.lakehouse_bronze`
OPTIONS (
  location = '${BQ_REGION}',
  storage_billing_model = 'LOGICAL',
  description = 'Bronze landing zone using LOGICAL billing for high-churn ingestion'
);

CREATE SCHEMA IF NOT EXISTS `${PROJECT_ID}.lakehouse_silver`
OPTIONS (
  location = '${BQ_REGION}',
  storage_billing_model = 'PHYSICAL',
  description = 'Silver curated zone using PHYSICAL billing for high-compression Capacitor storage'
);

CREATE SCHEMA IF NOT EXISTS `${PROJECT_ID}.lakehouse_gold`
OPTIONS (
  location = '${BQ_REGION}',
  storage_billing_model = 'PHYSICAL',
  description = 'Gold serving data products co-located in us-central1'
);

-- 1. Bronze Raw Retail Orders (includes semi-structured JSON payload)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.lakehouse_bronze.orders_raw` (
  order_id STRING NOT NULL,
  customer_id STRING NOT NULL,
  region STRING NOT NULL,
  channel STRING NOT NULL,
  status STRING NOT NULL,
  total_usd NUMERIC NOT NULL,
  order_ts TIMESTAMP NOT NULL,
  payload_json JSON
)
PARTITION BY DATE(order_ts)
CLUSTER BY region, status
OPTIONS (
  description = 'Synthetic Bronze retail order events (zero real PII)'
);

-- 2. Lexical Search Index over Bronze semi-structured JSON payloads
CREATE SEARCH INDEX IF NOT EXISTS idx_orders_raw_payload
ON `${PROJECT_ID}.lakehouse_bronze.orders_raw` (payload_json);

-- 3. Silver Curated Customers (synthetic reserved *.example.com emails for DLP labs)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.lakehouse_silver.customers` (
  customer_id STRING NOT NULL,
  display_name STRING NOT NULL,
  synthetic_email STRING NOT NULL,
  synthetic_label STRING NOT NULL,
  region STRING NOT NULL,
  tier STRING NOT NULL,
  created_ts TIMESTAMP NOT NULL
)
CLUSTER BY region, tier
OPTIONS (
  description = 'Synthetic Silver customer dimension (SYNTHETIC_DEMO_ONLY)'
);

-- 4. Silver Temporal RANGE<DATE> SCD Type 2 Customer History
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.lakehouse_silver.customer_tier_scd2` (
  customer_id STRING NOT NULL,
  tier STRING NOT NULL,
  region STRING NOT NULL,
  valid_period RANGE<DATE> NOT NULL,
  is_current BOOL NOT NULL
)
CLUSTER BY customer_id, region
OPTIONS (
  description = 'Temporal SCD2 customer tiers using native GoogleSQL RANGE<DATE>'
);

-- 5. Silver Geospatial Supply-Chain Shipments (GEOGRAPHY points and polygons)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.lakehouse_silver.shipments_geo` (
  shipment_id STRING NOT NULL,
  order_id STRING NOT NULL,
  hub_name STRING NOT NULL,
  weight_kg FLOAT64 NOT NULL,
  dispatched_ts TIMESTAMP NOT NULL,
  origin_point GEOGRAPHY NOT NULL,
  service_zone GEOGRAPHY NOT NULL
)
PARTITION BY DATE(dispatched_ts)
CLUSTER BY hub_name
OPTIONS (
  description = 'Synthetic geospatial supply-chain shipments with GEOGRAPHY columns'
);

-- 6. Silver Finance Ledger CDC Events
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.lakehouse_silver.finance_ledger` (
  entry_id STRING NOT NULL,
  account_code STRING NOT NULL,
  cost_center STRING NOT NULL,
  currency STRING NOT NULL,
  amount_usd NUMERIC NOT NULL,
  change_type STRING NOT NULL,
  posted_ts TIMESTAMP NOT NULL
)
PARTITION BY DATE(posted_ts)
CLUSTER BY cost_center, account_code
OPTIONS (
  description = 'Synthetic regional finance ledger entries'
);

-- 7. BigQuery Managed Apache Iceberg Table backed by GCS in us-central1
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.managed_iceberg_orders` (
  order_id STRING,
  customer_id STRING,
  region STRING,
  status STRING,
  total_usd FLOAT64,
  order_date DATE
)
CLUSTER BY region, status
WITH CONNECTION `${PROJECT_ID}.${BQ_REGION}.${BQ_CONNECTION}`
OPTIONS (
  file_format = 'PARQUET',
  table_format = 'ICEBERG',
  storage_uri = 'gs://${GCS_BUCKET}/silver/managed_iceberg_orders'
);

-- 8. Four-Part Lakehouse Iceberg REST Catalog Gold Table (P.C.N.T)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders` (
  order_id STRING,
  customer_id STRING,
  region STRING,
  channel STRING,
  total_usd FLOAT64,
  order_date DATE
)
OPTIONS (
  description = 'Gold Iceberg REST catalog table addressed via 4-part P.C.N.T namespace'
);

-- 9. Deterministic Synthetic Seed Rows (idempotent MERGE-free fresh-table demo inserts)
INSERT INTO `${PROJECT_ID}.lakehouse_bronze.orders_raw`
  (order_id, customer_id, region, channel, status, total_usd, order_ts, payload_json)
VALUES
  ('ORD-000001', 'CUST-00001', 'us-central1', 'web', 'COMPLETED', NUMERIC '149.50', TIMESTAMP '2026-06-01 10:15:00+00', JSON '{"synthetic": true, "promo": "CAMP-1", "items": 2}'),
  ('ORD-000002', 'CUST-00002', 'us-east1', 'mobile', 'SHIPPED', NUMERIC '89.00', TIMESTAMP '2026-06-02 14:30:00+00', JSON '{"synthetic": true, "promo": "CAMP-2", "items": 1}'),
  ('ORD-000003', 'CUST-00003', 'us-west1', 'partner_api', 'COMPLETED', NUMERIC '420.75', TIMESTAMP '2026-06-03 09:05:00+00', JSON '{"synthetic": true, "promo": "CAMP-3", "items": 5}'),
  ('ORD-000004', 'CUST-00004', 'europe-west4', 'store_pos', 'COMPLETED', NUMERIC '215.20', TIMESTAMP '2026-06-04 16:45:00+00', JSON '{"synthetic": true, "promo": "CAMP-1", "items": 3}');

INSERT INTO `${PROJECT_ID}.lakehouse_silver.customers`
  (customer_id, display_name, synthetic_email, synthetic_label, region, tier, created_ts)
VALUES
  ('CUST-00001', 'Synthetic Customer 00001', 'customer.00001@acme.example.com', 'SYNTHETIC_DEMO_ONLY', 'us-central1', 'ENTERPRISE', TIMESTAMP '2025-01-15 00:00:00+00'),
  ('CUST-00002', 'Synthetic Customer 00002', 'customer.00002@acme.example.com', 'SYNTHETIC_DEMO_ONLY', 'us-east1', 'PLUS', TIMESTAMP '2025-03-10 00:00:00+00'),
  ('CUST-00003', 'Synthetic Customer 00003', 'customer.00003@acme.example.com', 'SYNTHETIC_DEMO_ONLY', 'us-west1', 'STANDARD', TIMESTAMP '2025-05-22 00:00:00+00'),
  ('CUST-00004', 'Synthetic Customer 00004', 'customer.00004@acme.example.com', 'SYNTHETIC_DEMO_ONLY', 'europe-west4', 'ENTERPRISE', TIMESTAMP '2025-07-04 00:00:00+00');

INSERT INTO `${PROJECT_ID}.lakehouse_silver.customer_tier_scd2`
  (customer_id, tier, region, valid_period, is_current)
VALUES
  ('CUST-00001', 'PLUS', 'us-central1', RANGE(DATE '2025-01-01', DATE '2026-01-01'), FALSE),
  ('CUST-00001', 'ENTERPRISE', 'us-central1', RANGE(DATE '2026-01-01', DATE '2026-12-31'), TRUE),
  ('CUST-00002', 'STANDARD', 'us-east1', RANGE(DATE '2025-01-01', DATE '2026-01-01'), FALSE),
  ('CUST-00002', 'PLUS', 'us-east1', RANGE(DATE '2026-01-01', DATE '2026-12-31'), TRUE);

INSERT INTO `${PROJECT_ID}.lakehouse_silver.shipments_geo`
  (shipment_id, order_id, hub_name, weight_kg, dispatched_ts, origin_point, service_zone)
VALUES
  ('SHP-000001', 'ORD-000001', 'des-moines-hub', 12.4, TIMESTAMP '2026-06-01 12:00:00+00', ST_GEOGFROMTEXT('POINT(-93.6091 41.5868)'), ST_GEOGFROMTEXT('POLYGON((-93.69 41.51, -93.53 41.51, -93.53 41.67, -93.69 41.67, -93.69 41.51))')),
  ('SHP-000002', 'ORD-000002', 'atlanta-hub', 4.8, TIMESTAMP '2026-06-02 16:00:00+00', ST_GEOGFROMTEXT('POINT(-84.3880 33.7490)'), ST_GEOGFROMTEXT('POLYGON((-84.47 33.67, -84.31 33.67, -84.31 33.83, -84.47 33.83, -84.47 33.67))'));

-- 10. Gold Serving Regional Revenue View & Primary Workshop Table
CREATE OR REPLACE VIEW `${PROJECT_ID}.lakehouse_gold.regional_revenue_v` AS
SELECT
  o.region,
  c.tier,
  COUNT(*) AS order_count,
  SUM(o.total_usd) AS gross_revenue_usd
FROM `${PROJECT_ID}.lakehouse_bronze.orders_raw` AS o
INNER JOIN `${PROJECT_ID}.lakehouse_silver.customers` AS c
  ON o.customer_id = c.customer_id
WHERE o.status = 'COMPLETED'
GROUP BY o.region, c.tier;

CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.gold_orders` (
  order_id STRING NOT NULL,
  customer_id STRING NOT NULL,
  region STRING NOT NULL,
  total_usd NUMERIC NOT NULL,
  order_date DATE NOT NULL
)
PARTITION BY order_date
CLUSTER BY region
OPTIONS (
  description = 'Primary workshop Gold orders table for RLS, lineage, and capstone labs'
);

-- 11. Sample Row-Level Security Policies on Gold Orders
--     Scoped dynamically to SESSION_USER() so IAM domain validation and Org Policies succeed
--     without referencing non-existent domains; substitute scoped Google Groups in production.
--     Includes a companion TRUE-filter admin policy (BigQuery RLS anti-lockout pattern) so the
--     active workshop owner can run CREATE SNAPSHOT TABLE ... CLONE (Lesson 08.4).
EXECUTE IMMEDIATE FORMAT(
  """
  CREATE OR REPLACE ROW ACCESS POLICY rls_us_central1_region
  ON `%s.%s.gold_orders`
  GRANT TO ('%s%s')
  FILTER USING (region = 'us-central1')
  """,
  '${PROJECT_ID}',
  '${BQ_DATASET}',
  IF(ENDS_WITH(SESSION_USER(), '.gserviceaccount.com'), 'serviceAccount:', 'user:'),
  SESSION_USER()
);

EXECUTE IMMEDIATE FORMAT(
  """
  CREATE OR REPLACE ROW ACCESS POLICY rls_workshop_admin_full_access
  ON `%s.%s.gold_orders`
  GRANT TO ('%s%s')
  FILTER USING (TRUE)
  """,
  '${PROJECT_ID}',
  '${BQ_DATASET}',
  IF(ENDS_WITH(SESSION_USER(), '.gserviceaccount.com'), 'serviceAccount:', 'user:'),
  SESSION_USER()
);
