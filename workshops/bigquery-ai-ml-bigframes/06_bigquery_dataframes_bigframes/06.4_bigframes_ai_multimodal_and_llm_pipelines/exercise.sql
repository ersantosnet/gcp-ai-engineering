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
-- Lesson 06.4 Exercise: Multimodal Tower Inspection + Churn Enrichment Pipeline
-- ============================================================================

-- TODO 1: Create `${PROJECT_ID}.${BQ_DATASET}.solution_06_4_tower_enriched` joining
-- `telecom_churn_events` aggregated by `primary_tower_id` with `OBJ.MAKE_REF` pointing
-- to `telecom_tower_inspection_042.pdf` and `tower_antenna_inspection.png`.
-- TODO 2: In exercise.py, use verified `bigframes==2.54.0` `bbq.obj.fetch_metadata`,
-- `bbq.obj.get_access_url(..., mode="r")`, `bbq.ai.classify`, and `bbq.ai.embed`
-- (NEVER `Series.blob`) to score tower risk alongside churn telemetry.
SELECT
  primary_tower_id,
  COUNT(*) AS subscribers,
  ROUND(AVG(dropped_call_rate), 4) AS avg_dropped_call_rate,
  ROUND(AVG(CAST(churned AS FLOAT64)), 4) AS churn_rate
FROM `${PROJECT_ID}.${BQ_DATASET}.telecom_churn_events`
GROUP BY primary_tower_id
ORDER BY churn_rate DESC;
