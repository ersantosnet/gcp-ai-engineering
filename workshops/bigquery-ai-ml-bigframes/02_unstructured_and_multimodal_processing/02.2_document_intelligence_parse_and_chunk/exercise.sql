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
-- Lesson 02.2 Exercise: Parse-Once SEC 10-K & Insurance Claims Chunking
-- ============================================================================
-- TODO 1: Create `${PROJECT_ID}.${BQ_DATASET}.solution_parsed_filings_raw` by calling
--         `AI.PARSE_DOCUMENT(claim_obj.object_ref, connection_id => ..., options => JSON '{"schema": "raw-docai"}') AS parsed_document`
--         for PDF rows (`mime_type = 'application/pdf'`), aliasing `claim_obj.object_ref AS ref`.
-- TODO 2: Run `AI.CHUNK_DOCUMENT` over `(SELECT ref, parsed_document FROM ...)`
--         with `chunk_size => 600` and return `chunk_id`, `start_page`, `end_page`, `content`, `status`.

SELECT
  claim_obj.claim_id,
  claim_obj.claim_type,
  claim_obj.mime_type,
  claim_obj.asset_uri
FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_objects` AS claim_obj
WHERE claim_obj.mime_type = 'application/pdf'
ORDER BY claim_obj.claim_id;
