-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 04.1 [LIVE-CORE]: Automated GCS/BigLake Discovery, Column Descriptions,
-- Relational Constraints (feeding schema-join TABLE_CONSTRAINTS precedence),
-- and Documentation Coverage Audit in `us-central1`.

-- 1. Register an unstructured BigLake Object Table over GCS blobs (for discovery & 04.2 GraphProfile)
CREATE EXTERNAL TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.bronze_contracts_obj`
WITH CONNECTION `${PROJECT_ID}.${BQ_REGION}.${BQ_CONNECTION}`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://${GCS_BUCKET}/bronze/contracts/*'],
  max_staleness = INTERVAL 30 MINUTE,
  metadata_cache_mode = 'AUTOMATIC'
);

-- 2. Create a governed table with explicit NOT ENFORCED constraints so Knowledge Catalog
--    automatic data-relationships ranks the join at TABLE_CONSTRAINTS (> QUERY_HISTORY > AGENT)
CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.governed_customers_dim` (
  customer_id STRING NOT NULL OPTIONS (description = 'Canonical surrogate key linked to Glossary term Active Customer'),
  region STRING NOT NULL OPTIONS (description = 'Primary GCP regional operating territory'),
  tier STRING NOT NULL OPTIONS (description = 'Commercial account tier: STANDARD, PLUS, or ENTERPRISE'),
  PRIMARY KEY (customer_id) NOT ENFORCED
)
CLUSTER BY region, tier
OPTIONS (
  description = 'Governed Silver customer dimension for Knowledge Catalog AI Insights and schema-join discovery',
  labels = [('domain', 'commercial'), ('medallion', 'silver'), ('governance_lesson', '04_1')]
);

CREATE TABLE IF NOT EXISTS `${PROJECT_ID}.${BQ_DATASET}.governed_orders_fact` (
  order_id STRING NOT NULL OPTIONS (description = 'Immutable order identifier linked to Glossary term Retail Order'),
  customer_id STRING NOT NULL OPTIONS (description = 'Foreign key referencing governed_customers_dim.customer_id'),
  region STRING NOT NULL OPTIONS (description = 'Fulfillment region co-located in us-central1'),
  total_usd NUMERIC NOT NULL OPTIONS (description = 'Gross order total in USD prior to rebates'),
  order_date DATE NOT NULL OPTIONS (description = 'UTC calendar date of order placement'),
  PRIMARY KEY (order_id) NOT ENFORCED,
  FOREIGN KEY (customer_id)
    REFERENCES `${PROJECT_ID}.${BQ_DATASET}.governed_customers_dim` (customer_id) NOT ENFORCED
)
PARTITION BY order_date
CLUSTER BY region
OPTIONS (
  description = 'Governed Gold-ready retail orders fact table with explicit FK constraint for schema-join',
  labels = [('domain', 'commercial'), ('medallion', 'gold'), ('governance_lesson', '04_1')]
);

-- 3. Audit column-level documentation coverage before running DataDocumentationSpec AI Insights
SELECT
  table_name,
  COUNT(*) AS total_columns,
  COUNTIF(description IS NOT NULL AND TRIM(description) != '') AS documented_columns,
  ROUND(
    SAFE_DIVIDE(
      COUNTIF(description IS NOT NULL AND TRIM(description) != ''),
      COUNT(*)
    ) * 100.0,
    1
  ) AS coverage_pct
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.COLUMN_FIELD_PATHS`
WHERE table_name IN ('governed_customers_dim', 'governed_orders_fact', 'gold_orders')
GROUP BY table_name
ORDER BY coverage_pct ASC, table_name ASC
LIMIT 50;

-- 4. Inspect declared PRIMARY KEY and FOREIGN KEY constraints feeding schema-join precedence
SELECT
  table_name,
  constraint_name,
  constraint_type,
  enforced
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLE_CONSTRAINTS`
WHERE table_name IN ('governed_customers_dim', 'governed_orders_fact')
ORDER BY table_name, constraint_type
LIMIT 50;
