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
-- Lesson 02.1 Exercise: Build a Governed Multimodal Insurance ObjectRef Table
-- ============================================================================
-- TODO 1: Create `${PROJECT_ID}.${BQ_DATASET}.solution_insurance_asset_catalog`
--         by enriching `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_metadata`
--         with `OBJ.FETCH_METADATA(OBJ.MAKE_REF(asset_uri, '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'))`
--         plus a VPC-SC direct reference `OBJ.MAKE_REF(asset_uri)`.
-- TODO 2: Query the table using alias `AS claim_table` (NEVER `AS ref`!) and emit
--         both `OBJ.GET_ACCESS_URL(claim_table.delegated_ref, 'r', INTERVAL 1 HOUR)`
--         and `OBJ.GET_READ_URL(claim_table.delegated_ref)`.

SELECT
  claim_table.claim_id,
  claim_table.policy_id,
  claim_table.claim_type,
  claim_table.mime_type,
  claim_table.asset_uri
FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_metadata` AS claim_table
ORDER BY claim_table.claim_id
LIMIT 10;
