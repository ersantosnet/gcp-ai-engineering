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
-- Lesson 06.4 Solution: Multimodal Tower Inspection + Churn Enrichment Table
-- ============================================================================

-- 1. Build multimodal tower table joining churn metrics with GCS ObjectRef pointers
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_06_4_tower_enriched` AS
WITH tower_kpis AS (
  SELECT
    primary_tower_id AS tower_id,
    COUNT(*) AS subscribers,
    ROUND(AVG(dropped_call_rate), 4) AS avg_dropped_call_rate,
    ROUND(AVG(CAST(churned AS FLOAT64)), 4) AS churn_rate
  FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
  GROUP BY primary_tower_id
),
tower_assets AS (
  SELECT
    'TWR-NE-042' AS tower_id,
    CONCAT('gs://${GCS_BUCKET}/multimodal_samples/pdfs/telecom_tower_inspection_042.pdf') AS asset_uri,
    'Sector B down-tilt drift causing elevated dropped calls and 5G subscriber churn.' AS inspection_summary
  UNION ALL
  SELECT
    'TWR-NE-019',
    CONCAT('gs://${GCS_BUCKET}/multimodal_samples/images/tower_antenna_inspection.png'),
    'Routine visual inspection passed with minor bracket oxidation.'
)
SELECT
  k.tower_id,
  k.subscribers,
  k.avg_dropped_call_rate,
  k.churn_rate,
  a.asset_uri,
  a.inspection_summary,
  OBJ.MAKE_REF(a.asset_uri, '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}') AS object_ref
FROM tower_kpis AS k
JOIN tower_assets AS a
  USING (tower_id);

-- 2. Parse PDF chunks with raw-docai and enrich with AI.CLASSIFY + AI.EMBED
SELECT
  tower_id,
  subscribers,
  avg_dropped_call_rate,
  churn_rate,
  AI.CLASSIFY(
    inspection_summary,
    categories => ['urgent_rf_repair', 'routine_maintenance', 'healthy'],
    endpoint => 'gemini-3.5-flash-lite'
  ) AS dispatch_priority,
  ARRAY_LENGTH(
    AI.EMBED(inspection_summary, endpoint => 'gemini-embedding-2').result
  ) AS embedding_dim
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_06_4_tower_enriched`
ORDER BY churn_rate DESC;
