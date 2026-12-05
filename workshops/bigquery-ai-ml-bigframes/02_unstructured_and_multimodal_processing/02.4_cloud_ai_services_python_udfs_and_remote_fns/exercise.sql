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
-- Lesson 02.4 Exercise: Persistent Python UDF & Cloud AI Service Integration
-- ============================================================================
-- TODO 1: Create a persistent dataset-scoped Python UDF named
--         `${PROJECT_ID}.${BQ_DATASET}.solution_normalize_claim` using
--         `LANGUAGE python`, `runtime_version = 'python-3.11'`, and
--         `entry_point = 'normalize_claim'` (NEVER `CREATE TEMP FUNCTION`!).
-- TODO 2: Create `${PROJECT_ID}.${BQ_DATASET}.solution_cloud_translate_model`
--         (`CLOUD_AI_TRANSLATE_V3`) and join normalized claim keys with
--         translated multilingual review notes.

SELECT
  claim_id,
  policy_id,
  claim_type,
  estimated_repair_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_metadata`
ORDER BY claim_id
LIMIT 5;
