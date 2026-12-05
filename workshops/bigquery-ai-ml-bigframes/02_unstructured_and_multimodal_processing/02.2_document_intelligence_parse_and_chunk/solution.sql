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
-- Lesson 02.2 Solution: Parse-Once (raw-docai) & Chunk-Many (AI.CHUNK_DOCUMENT)
-- Uses `solution_` table prefix to avoid colliding with `demo_` tables.
-- ============================================================================

CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_parsed_filings_raw` AS
SELECT
  claim_obj.claim_id,
  claim_obj.policy_id,
  claim_obj.claim_type,
  claim_obj.object_ref AS ref,
  AI.PARSE_DOCUMENT(
    claim_obj.object_ref,
    connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
    options => JSON '{"schema": "raw-docai"}'
  ) AS parsed_document
FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_objects` AS claim_obj
WHERE claim_obj.mime_type = 'application/pdf';

SELECT
  chunk_id,
  start_page,
  end_page,
  LENGTH(content) AS chunk_chars,
  SUBSTR(content, 1, 180) AS content_preview,
  status
FROM AI.CHUNK_DOCUMENT(
  (
    SELECT
      ref,
      parsed_document
    FROM `${PROJECT_ID}.${BQ_DATASET}.solution_parsed_filings_raw`
  ),
  chunk_size => 600
)
ORDER BY start_page, chunk_id
LIMIT 15;
