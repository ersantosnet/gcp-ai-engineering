-- ============================================================================
-- Reference Solution (02_biglake_tables_storage_api_and_data_transfers)
-- ============================================================================
-- ============================================================================
CREATE OR REPLACE EXTERNAL TABLE `bq_ai_workshop.biglake_orders`
WITH CONNECTION `us.vertex-ai-conn`
OPTIONS (
  format = 'PARQUET',
  uris = ['gs://cloud-samples-data/bigquery/us-states/us-states.parquet'],
  max_staleness = INTERVAL 1 HOUR,
  metadata_cache_mode = 'AUTOMATIC'
);

CREATE OR REPLACE ROW ACCESS POLICY enterprise_churn_filter
ON `bq_ai_workshop.customer_churn_tabular`
GRANT TO ('domain:google.com')
FILTER USING (plan_tier = 'Enterprise');
