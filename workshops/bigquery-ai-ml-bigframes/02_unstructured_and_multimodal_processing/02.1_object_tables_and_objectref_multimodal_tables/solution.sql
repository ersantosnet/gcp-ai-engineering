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
-- Lesson 02.1 Solution: Governed Multimodal Insurance ObjectRef Catalog
-- Uses `solution_` table prefixes and explicit `AS claim_table` alias.
-- ============================================================================

CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_insurance_asset_catalog` AS
SELECT
  claim_table.claim_id,
  claim_table.policy_id,
  claim_table.claim_type,
  claim_table.mime_type,
  claim_table.estimated_repair_usd,
  claim_table.asset_uri,
  OBJ.FETCH_METADATA(
    OBJ.MAKE_REF(
      claim_table.asset_uri,
      '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'
    )
  ) AS delegated_ref,
  OBJ.MAKE_REF(claim_table.asset_uri) AS direct_vpc_sc_ref
FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_metadata` AS claim_table;

SELECT
  catalog.claim_id,
  catalog.policy_id,
  catalog.claim_type,
  catalog.mime_type,
  JSON_VALUE(catalog.delegated_ref.details, '$.gcs_metadata.content_type') AS fetched_content_type,
  OBJ.GET_ACCESS_URL(catalog.delegated_ref, 'r', INTERVAL 1 HOUR) AS runtime_access_url,
  OBJ.GET_READ_URL(catalog.delegated_ref).status AS read_url_status,
  catalog.direct_vpc_sc_ref.uri AS direct_uri
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_insurance_asset_catalog` AS catalog
ORDER BY catalog.claim_id
LIMIT 10;
