-- ============================================================================
-- Sub-Module 05.4: Property Graphs over BigLake / Apache Iceberg Lakehouse Tables
-- ============================================================================

-- 1. Example BigLake Managed Apache Iceberg Edge Table Definition
-- (Uncomment when running with a configured GCS bucket & Cloud Resource Connection)
/*
CREATE OR REPLACE TABLE `bq_graph_workshop.iceberg_cross_border_wires` (
  wire_id STRING,
  src_account_id STRING,
  dst_account_id STRING,
  wire_amount_usd FLOAT64,
  correspondent_bic STRING
)
WITH CONNECTION `us.vertex-ai-conn`
OPTIONS (
  file_format = 'PARQUET',
  table_format = 'ICEBERG',
  storage_uri = 'gs://your-lakehouse-bucket/iceberg/cross_border_wires'
);
*/

-- 2. Querying `FinGraph` Across Domestic & Cross-Border Channels
GRAPH `bq_graph_workshop.FinGraph`
MATCH (src:Account)-[t:Transfers]->(dst:Account)
WHERE t.channel IN ('SWIFT', 'CRYPTO_BRIDGE')
RETURN
  src.account_id AS origin_account,
  src.bank_name AS origin_bank,
  dst.account_id AS destination_account,
  dst.bank_name AS destination_bank,
  t.channel AS clearing_channel,
  t.amount AS amount_usd
ORDER BY amount_usd DESC;
