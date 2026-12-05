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
-- Lesson 07.2 Solution: BigLake Parquet Governance & Storage Billing Advisor
-- Uses `solution_` prefixes so concurrent runs never collide with `demo_`.
-- ============================================================================

-- 1. Export logistics_shipments into a dedicated solution Parquet prefix
EXPORT DATA OPTIONS (
  uri = 'gs://${GCS_BUCKET}/lakehouse/solution_shipments/part-*.parquet',
  format = 'PARQUET',
  overwrite = true
) AS
SELECT
  shipment_id,
  origin_hub,
  dest_hub,
  carrier,
  transit_hours,
  delay_flag
FROM `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments`;

-- 2. Register a governed BigLake Parquet External Table using the Cloud Resource Connection
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_biglake_shipments_parquet`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  format = 'PARQUET',
  uris = ['gs://${GCS_BUCKET}/lakehouse/solution_shipments/*.parquet']
);

-- 3. Query BigLake Parquet lanes with column projection
SELECT
  carrier,
  COUNT(*) AS total_shipments,
  SUM(delay_flag) AS delayed_shipments,
  ROUND(AVG(transit_hours), 2) AS avg_transit_hours
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_biglake_shipments_parquet`
GROUP BY carrier
ORDER BY delayed_shipments DESC, carrier ASC;

-- 4. Classify dataset tables by storage plane via dataset-scoped INFORMATION_SCHEMA
--    (region-*.INFORMATION_SCHEMA.TABLE_STORAGE requires roles/bigquery.resourceViewer)
SELECT
  t.table_type,
  COUNT(DISTINCT t.table_name) AS table_count,
  COUNTIF(o.option_name = 'uris') AS external_uri_bindings,
  IF(t.table_type = 'EXTERNAL', 'BIGLAKE_GCS_STORAGE', 'NATIVE_CAPACITOR_STORAGE') AS storage_plane
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES` AS t
LEFT JOIN `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLE_OPTIONS` AS o
  ON t.table_name = o.table_name
GROUP BY t.table_type
ORDER BY table_count DESC
LIMIT 15;
