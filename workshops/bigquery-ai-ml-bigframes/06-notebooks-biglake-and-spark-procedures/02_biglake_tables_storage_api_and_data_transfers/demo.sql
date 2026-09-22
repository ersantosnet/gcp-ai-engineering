-- ============================================================================
-- Sub-Module 06.2: BigLake Tables, Apache Iceberg & Row-Level Security
-- ============================================================================

-- 1. Create a BigLake External Table over Parquet with Metadata Caching
CREATE OR REPLACE EXTERNAL TABLE `bq_ai_workshop.biglake_customer_events`
WITH CONNECTION `us.vertex-ai-conn`
OPTIONS (
  format = 'PARQUET',
  uris = ['gs://cloud-samples-data/bigquery/us-states/us-states.parquet'],
  max_staleness = INTERVAL 30 MINUTE,
  metadata_cache_mode = 'AUTOMATIC'
);

-- 2. Create a BigLake Managed Apache Iceberg Table (ACID DML over GCS)
-- (Requires a writable GCS bucket URI authorized on `us.vertex-ai-conn`)
/*
CREATE OR REPLACE TABLE `bq_ai_workshop.iceberg_support_audit_log` (
  ticket_id STRING,
  customer_tier STRING,
  category STRING,
  processed_at TIMESTAMP
)
CLUSTER BY (customer_tier, category)
WITH CONNECTION `us.vertex-ai-conn`
OPTIONS (
  file_format = 'PARQUET',
  table_format = 'ICEBERG',
  storage_uri = 'gs://your-project-lakehouse-bucket/iceberg/support_audit_log'
);
*/

-- 3. Apply Fine-Grained Row-Level Security (`CREATE ROW ACCESS POLICY`)
CREATE OR REPLACE ROW ACCESS POLICY enterprise_tier_policy
ON `bq_ai_workshop.support_tickets`
GRANT TO ('domain:google.com')
FILTER USING (customer_tier IN ('Enterprise', 'Pro'));
