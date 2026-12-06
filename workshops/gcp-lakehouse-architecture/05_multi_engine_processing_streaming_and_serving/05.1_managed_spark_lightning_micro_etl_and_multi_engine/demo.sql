-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 05.1 [LIVE-OPT-IN] — Spark Stored Procedures, 4-Part P.C.N.T Reads & Graph-over-Iceberg.
-- Writable target location: ${BQ_REGION} (default: us-central1).
-- Opt-in prerequisite: Spark Cloud resource connection with roles/bigquery.dataEditor
-- and roles/storage.objectUser on its service account (infra enable_spark_network = true).

-- 1. Apache Spark Stored Procedure over the Lakehouse runtime catalog (BigQueryMetastoreCatalog)
CREATE OR REPLACE PROCEDURE `${PROJECT_ID}.${BQ_DATASET}.sp_iceberg_regional_rollup`(
  target_region STRING
)
WITH CONNECTION `${PROJECT_ID}.${BQ_REGION}.${BQ_CONNECTION}`
OPTIONS (
  engine = 'SPARK',
  runtime_version = '2.2',
  properties = [
    ('spark.dataproc.engine', 'lightningEngine'),
    ('spark.sql.catalog.${LAKEHOUSE_CATALOG}', 'org.apache.iceberg.spark.SparkCatalog'),
    ('spark.sql.catalog.${LAKEHOUSE_CATALOG}.type', 'rest'),
    ('spark.sql.catalog.${LAKEHOUSE_CATALOG}.uri', 'https://biglake.${BQ_REGION}.rep.googleapis.com/iceberg/v1/restcatalog'),
    ('spark.sql.catalog.${LAKEHOUSE_CATALOG}.warehouse', 'gs://${GCS_BUCKET}'),
    ('spark.sql.catalog.${LAKEHOUSE_CATALOG}.header.x-goog-user-project', '${PROJECT_ID}'),
    ('spark.sql.catalog.${LAKEHOUSE_CATALOG}.header.X-Iceberg-Access-Delegation', 'vended-credentials'),
    ('spark.sql.catalog.${LAKEHOUSE_CATALOG}.rest.auth.type', 'org.apache.iceberg.gcp.auth.GoogleAuthManager')
  ]
)
LANGUAGE python AS R"""
import os
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

spark = SparkSession.builder.appName("lakehouse_05_1_rollup").getOrCreate()
region_filter = os.environ.get("BIGQUERY_PROC_PARAM.target_region", "us-central1").strip('"')
source_df = spark.table("${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders")
summary_df = (
    source_df.filter(F.col("region") == region_filter)
    .groupBy("region", "channel")
    .agg(
        F.count("*").alias("order_count"),
        F.round(F.sum("total_usd"), 2).alias("gross_revenue_usd"),
    )
)
summary_df.show(20, truncate=False)
""";

-- 2. Read the same 4-part P.C.N.T Lakehouse Iceberg REST table directly from BigQuery SQL
SELECT
  region,
  channel,
  COUNT(*) AS order_count,
  ROUND(SUM(total_usd), 2) AS gross_revenue_usd
FROM `${PROJECT_ID}.${LAKEHOUSE_CATALOG}.${ICEBERG_NAMESPACE}.gold_orders`
WHERE order_date >= DATE '2026-01-01'
GROUP BY region, channel
ORDER BY gross_revenue_usd DESC
LIMIT 25;

-- 3. Graph-over-Iceberg Bridge: Zero-copy ISO GQL Property Graph over regional customer & order tables
CREATE OR REPLACE PROPERTY GRAPH `${PROJECT_ID}.${BQ_DATASET}.lakehouse_commerce_graph`
NODE TABLES (
  `${PROJECT_ID}.lakehouse_silver.customers`
    KEY (customer_id)
    LABEL Customer
    PROPERTIES (customer_id, region, tier),
  `${PROJECT_ID}.${BQ_DATASET}.managed_iceberg_orders`
    KEY (order_id)
    LABEL OrderNode
    PROPERTIES (order_id, region, status, total_usd, order_date)
)
EDGE TABLES (
  `${PROJECT_ID}.${BQ_DATASET}.managed_iceberg_orders` AS placed_order_edge
    KEY (order_id)
    SOURCE KEY (customer_id) REFERENCES customers (customer_id)
    DESTINATION KEY (order_id) REFERENCES managed_iceberg_orders (order_id)
    LABEL PLACED
    PROPERTIES (order_date, total_usd)
);

-- 4. ISO GQL pattern traversal over the Iceberg-backed property graph (us-central1)
GRAPH `${PROJECT_ID}.${BQ_DATASET}.lakehouse_commerce_graph`
MATCH (c:Customer)-[p:PLACED]->(o:OrderNode)
WHERE c.tier = 'ENTERPRISE'
RETURN
  c.region AS customer_region,
  o.status AS order_status,
  COUNT(o.order_id) AS enterprise_orders,
  ROUND(SUM(p.total_usd), 2) AS enterprise_revenue_usd
GROUP BY customer_region, order_status
ORDER BY enterprise_revenue_usd DESC
LIMIT 20;
