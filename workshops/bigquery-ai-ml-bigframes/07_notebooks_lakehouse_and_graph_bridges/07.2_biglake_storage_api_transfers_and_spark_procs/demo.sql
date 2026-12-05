-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Licensed under the Apache License, Version 2.0 (the "License");
-- you may not use this file except in compliance with the License.
-- You may obtain a copy of the License at
--
--     https://www.apache.org/licenses/LICENSE-2.0
--
-- Unless required by applicable law or agreed to in writing, software
-- distributed under the License is distributed on an "AS IS" BASIS,
-- WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
-- See the License for the specific language governing permissions and
-- limitations under the License.
--
-- ============================================================================
-- Lesson 07.2 Demo: BigLake Tables, Storage API, Transfers & Spark Procedures
-- Vertical: Logistics Lakehouse Storage (`logistics_shipments`)
-- ============================================================================

-- 1. Export native logistics_shipments to open Parquet files in GCS
EXPORT DATA OPTIONS (
  uri = 'gs://${GCS_BUCKET}/lakehouse/demo_shipments/part-*.parquet',
  format = 'PARQUET',
  overwrite = true
) AS
SELECT
  shipment_id,
  origin_hub,
  dest_hub,
  origin_lat,
  origin_lon,
  carrier,
  transit_hours,
  delay_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`;

-- 2. Create a governed BigLake External Table over the CSV multimodal fixture in GCS
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_biglake_shipments_csv`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  format = 'CSV',
  skip_leading_rows = 1,
  uris = ['gs://${GCS_BUCKET}/multimodal_samples/tabular/logistics_shipments.csv']
);

-- 3. Create a governed BigLake External Table over the exported Parquet files in GCS
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_biglake_shipments_parquet`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  format = 'PARQUET',
  uris = ['gs://${GCS_BUCKET}/lakehouse/demo_shipments/*.parquet']
);

-- 4. Query the BigLake Parquet table with column pruning (only 4 of 8 columns read)
SELECT
  origin_hub,
  carrier,
  COUNT(*) AS shipment_count,
  ROUND(AVG(transit_hours), 2) AS avg_transit_hours,
  SUM(delay_flag) AS delayed_shipments
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_biglake_shipments_parquet`
GROUP BY origin_hub, carrier
ORDER BY delayed_shipments DESC, avg_transit_hours DESC
LIMIT 10;

-- 5. Audit dataset-scoped native vs. BigLake external tables & table options
--    Note: Project/org-wide `region-*.INFORMATION_SCHEMA.TABLE_STORAGE` requires
--    `roles/bigquery.resourceViewer`; dataset-scoped `INFORMATION_SCHEMA.TABLES`
--    and `INFORMATION_SCHEMA.TABLE_OPTIONS` work under least-privilege dataset IAM.
SELECT
  t.table_name,
  t.table_type,
  t.creation_time,
  COUNT(o.option_name) AS configured_option_count,
  STRING_AGG(o.option_name, ', ' ORDER BY o.option_name) AS table_options
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES` AS t
LEFT JOIN `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLE_OPTIONS` AS o
  ON t.table_name = o.table_name
GROUP BY t.table_name, t.table_type, t.creation_time
ORDER BY t.table_type, t.table_name
LIMIT 15;

-- Admin FinOps reference (requires project/org-level roles/bigquery.resourceViewer):
-- SELECT
--   table_name,
--   ROUND(active_logical_bytes / POW(1024, 2), 3) AS active_logical_mib,
--   ROUND(active_physical_bytes / POW(1024, 2), 3) AS active_physical_mib,
--   ROUND(SAFE_DIVIDE(active_logical_bytes, NULLIF(active_physical_bytes, 0)), 2) AS compression_ratio
-- FROM `${PROJECT_ID}.region-${BQ_LOCATION}.INFORMATION_SCHEMA.TABLE_STORAGE`
-- WHERE table_schema = '${BQ_DATASET}'
-- ORDER BY active_logical_bytes DESC;

-- Reference Serverless Spark Stored Procedure DDL (requires a SPARK-type BigQuery connection
-- and PySpark main_file_uri staged in GCS; zero local single-node JVM Spark):
-- CREATE OR REPLACE PROCEDURE `${PROJECT_ID}.${BQ_DATASET}.demo_score_logistics_lanes`(
--   IN min_transit_hours FLOAT64,
--   OUT delayed_lane_count INT64
-- )
-- WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.bq_spark_conn`
-- OPTIONS (
--   engine = 'SPARK',
--   runtime_version = '2.2',
--   main_file_uri = 'gs://${GCS_BUCKET}/spark_procs/score_lanes.py'
-- )
-- LANGUAGE PYTHON;
