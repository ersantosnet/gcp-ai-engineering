-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.1 [LIVE-CORE]: Pure Physical Medallion & Zero-Copy Copy-on-Write Clones/Snapshots
-- Writable location: ${BQ_REGION} (default us-central1).

-- 1. Physical Medallion separation: LOGICAL billing for high-churn Bronze, PHYSICAL for Gold.
CREATE SCHEMA IF NOT EXISTS `${PROJECT_ID}.lakehouse_bronze`
OPTIONS (
  location = '${BQ_REGION}',
  storage_billing_model = 'LOGICAL',
  description = 'Lesson 03.1 immutable Bronze schema (LOGICAL billing for high-churn landing)'
);

CREATE SCHEMA IF NOT EXISTS `${PROJECT_ID}.lakehouse_gold`
OPTIONS (
  location = '${BQ_REGION}',
  storage_billing_model = 'PHYSICAL',
  description = 'Lesson 03.1 curated Gold schema (PHYSICAL billing for compressed serving)'
);

-- 2. Base Bronze table seeded with deterministic synthetic zero-PII orders.
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.lakehouse_bronze.l031_orders_base` (
  order_id STRING NOT NULL,
  customer_id STRING NOT NULL,
  region STRING NOT NULL,
  status STRING NOT NULL,
  total_usd NUMERIC NOT NULL,
  order_date DATE NOT NULL
)
PARTITION BY order_date
CLUSTER BY region, status
OPTIONS (
  description = 'Synthetic Bronze orders source for zero-copy clone and snapshot demo'
);

INSERT INTO `${PROJECT_ID}.lakehouse_bronze.l031_orders_base`
  (order_id, customer_id, region, status, total_usd, order_date)
VALUES
  ('ORD-3101', 'CUST-101', 'us-central1', 'COMPLETED', NUMERIC '120.00', DATE '2026-06-01'),
  ('ORD-3102', 'CUST-102', 'us-central1', 'COMPLETED', NUMERIC '245.50', DATE '2026-06-01'),
  ('ORD-3103', 'CUST-103', 'us-east1', 'PENDING', NUMERIC '88.25', DATE '2026-06-02');

-- 3. Zero-copy writable Table Clone for isolated QA testing (0 incremental bytes initially).
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.l031_orders_qa_clone`
CLONE `${PROJECT_ID}.lakehouse_bronze.l031_orders_base`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 24 HOUR),
  description = 'Zero-copy writable CoW QA clone diverging only on mutated blocks'
);

-- 4. Mutate only the QA clone (base Bronze table remains untouched; billed only for delta blocks).
INSERT INTO `${PROJECT_ID}.${BQ_DATASET}.l031_orders_qa_clone`
  (order_id, customer_id, region, status, total_usd, order_date)
VALUES
  ('ORD-3104-QA', 'CUST-104', 'us-central1', 'COMPLETED', NUMERIC '310.00', DATE '2026-06-02');

-- 5. Immutable read-only Table Snapshot (persists beyond BigQuery 7-day Time Travel ceiling).
CREATE SNAPSHOT TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.l031_orders_release_snap`
CLONE `${PROJECT_ID}.lakehouse_bronze.l031_orders_base`
OPTIONS (
  expiration_timestamp = TIMESTAMP_ADD(CURRENT_TIMESTAMP(), INTERVAL 7 DAY),
  description = 'Immutable point-in-time CoW snapshot for audit and rollback'
);

-- 6. Verify isolation: Bronze base & Snapshot keep 3 rows while QA clone contains the delta row.
SELECT
  'bronze_base' AS layer_name,
  COUNT(*) AS row_count,
  SUM(total_usd) AS gross_usd
FROM `${PROJECT_ID}.lakehouse_bronze.l031_orders_base`
UNION ALL
SELECT
  'qa_cow_clone' AS layer_name,
  COUNT(*) AS row_count,
  SUM(total_usd) AS gross_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.l031_orders_qa_clone`
UNION ALL
SELECT
  'release_snapshot' AS layer_name,
  COUNT(*) AS row_count,
  SUM(total_usd) AS gross_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.l031_orders_release_snap`
ORDER BY layer_name;

-- 7. Reference note: Iceberg WAP audit branch lifecycle executes in Managed Spark SQL:
--    ALTER TABLE lakehouse_catalog.medallion.gold_orders CREATE BRANCH audit_2026_06_01 RETAIN 1 DAYS;
--    CALL lakehouse_catalog.system.fast_forward('medallion.gold_orders', 'main', 'audit_2026_06_01');
--    ALTER TABLE lakehouse_catalog.medallion.gold_orders DROP BRANCH audit_2026_06_01;
--    (Dropping temporary branches is required so gcp.biglake.table-management.enabled resumes auto-GC.)
