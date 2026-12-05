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
-- Lesson 07.2 Exercise: BigLake Parquet Governance & Storage Billing Advisor
-- ============================================================================
-- TODO 1: Export `${PROJECT_ID}.${BQ_DATASET}.logistics_shipments` to GCS Parquet
--         under `gs://${GCS_BUCKET}/lakehouse/solution_shipments/part-*.parquet`.
-- TODO 2: Create a governed BigLake external table `solution_biglake_shipments_parquet`
--         bound to `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`.
-- TODO 3: Query dataset-scoped `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES`
--         joined with `INFORMATION_SCHEMA.TABLE_OPTIONS` to classify `EXTERNAL`
--         BigLake tables vs. `BASE TABLE` native Capacitor storage planes.
--         (Project-wide `region-*.INFORMATION_SCHEMA.TABLE_STORAGE` requires
--         org/project-level `roles/bigquery.resourceViewer`.)

SELECT
  t.table_name,
  t.table_type,
  COUNT(o.option_name) AS configured_option_count
FROM `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLES` AS t
LEFT JOIN `${PROJECT_ID}.${BQ_DATASET}.INFORMATION_SCHEMA.TABLE_OPTIONS` AS o
  ON t.table_name = o.table_name
GROUP BY t.table_name, t.table_type
ORDER BY t.table_type, t.table_name
LIMIT 10;
