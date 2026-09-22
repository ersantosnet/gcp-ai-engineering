-- ============================================================================
-- Exercise 06.2: Governed Lakehouse Table with Row-Level Security
-- ============================================================================
-- TASK:
-- 1. Write a `CREATE OR REPLACE EXTERNAL TABLE` statement for `bq_ai_workshop.biglake_orders`
--    using connection `us.vertex-ai-conn`, format `PARQUET`, and `max_staleness = INTERVAL 1 HOUR`.
-- 2. Write a `CREATE OR REPLACE ROW ACCESS POLICY` on `bq_ai_workshop.customer_churn_tabular`
--    that restricts access to rows where `plan_tier = 'Enterprise'`.

-- [STARTER TODO]:
-- CREATE OR REPLACE EXTERNAL TABLE ...

-- ============================================================================
-- SOLUTION:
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
