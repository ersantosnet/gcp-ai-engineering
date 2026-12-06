-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 01.1 Demo SQL: Compare core Google Cloud Lakehouse table archetypes in `${BQ_REGION}`.

-- Archetype 1: BigQuery Native Table (Colossus / Capacitor managed storage, 3-part P.D.T)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.arch_native_orders` (
  order_id STRING NOT NULL,
  customer_id STRING NOT NULL,
  region STRING NOT NULL,
  total_usd NUMERIC NOT NULL,
  order_date DATE NOT NULL
)
PARTITION BY order_date
CLUSTER BY region
OPTIONS (
  description = 'Archetype 1: BigQuery Native Capacitor table for peak BI serving'
);

-- Archetype 2: Apache Iceberg Managed Table in BigQuery (customer GCS Parquet, BigQuery writer)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.arch_bq_managed_iceberg_orders` (
  order_id STRING,
  customer_id STRING,
  region STRING,
  total_usd FLOAT64,
  order_date DATE
)
CLUSTER BY region
WITH CONNECTION `${PROJECT_ID}.${BQ_REGION}.${BQ_CONNECTION}`
OPTIONS (
  file_format = 'PARQUET',
  table_format = 'ICEBERG',
  storage_uri = 'gs://${GCS_BUCKET}/silver/arch_bq_managed_iceberg_orders',
  description = 'Archetype 2: BigQuery-managed Apache Iceberg table in customer GCS bucket'
);

-- Archetype 3: Lakehouse Iceberg REST Catalog Table (4-part P.C.N.T, open multi-engine R/W)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.arch_rest_orders` (
  order_id STRING,
  customer_id STRING,
  region STRING,
  total_usd FLOAT64,
  order_date DATE
)
OPTIONS (
  description = 'Archetype 3: Lakehouse runtime catalog Iceberg REST table (4-part P.C.N.T)'
);

-- Archetype 5: BigLake Object Table over unstructured assets in Cloud Storage (read-only metadata)
CREATE EXTERNAL TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.arch_object_invoices`
WITH CONNECTION `${PROJECT_ID}.${BQ_REGION}.${BQ_CONNECTION}`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://${GCS_BUCKET}/bronze/invoices/*']
);

-- Inspect regional table metadata cataloged inside BigQuery
SELECT
  table_name,
  table_type,
  creation_time
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES`
WHERE table_name LIKE 'arch_%'
ORDER BY table_name;
