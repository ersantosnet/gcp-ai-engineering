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
-- Lesson 02.2 Demo: GA AI.PARSE_DOCUMENT (Parse-Once) & AI.CHUNK_DOCUMENT
-- Vertical: Insurance Claims & Financial Filings
-- Auto-provisions `bq-created-layout-parser` (roles/documentai.editor on first run).
-- ============================================================================

-- 1. Inspect flat reading-order blocks using default layout-v1 schema (options omitted)
--    Ideal for direct SQL inspection, table extraction, and agent tool responses.
SELECT
  INT64(block.id) AS block_id,
  JSON_VALUE(block.type) AS block_type,
  INT64(block.page_number) AS page_number,
  SUBSTR(JSON_VALUE(block.content), 1, 160) AS content_preview
FROM
  UNNEST(
    JSON_QUERY_ARRAY(
      AI.PARSE_DOCUMENT(
        'gs://cloud-samples-data/documentai/SampleDocuments/BANK_STATEMENT_PROCESSOR/lending_bankstatement.pdf',
        connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'
      ).blocks
    )
  ) AS block
ORDER BY block_id
LIMIT 10;

-- 2. Parse-Once pattern: materialize hierarchical raw-docai JSON into a permanent table
--    so repeated AI.CHUNK_DOCUMENT sweeps incur zero duplicate Document AI page charges.
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_parsed_claims_raw` AS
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

-- 3. Chunk-Many Sweep A (fine-grained 400-token chunks for precise RAG retrieval)
SELECT
  chunk_id,
  start_page,
  end_page,
  SUBSTR(content, 1, 200) AS chunk_preview,
  status
FROM AI.CHUNK_DOCUMENT(
  (
    SELECT
      ref,
      parsed_document
    FROM `${PROJECT_ID}.${BQ_DATASET}.demo_parsed_claims_raw`
  ),
  chunk_size => 400
)
ORDER BY start_page, chunk_id
LIMIT 10;

-- 4. Chunk-Many Sweep B (coarser 800-token chunks at $0 additional Document AI cost)
SELECT
  COUNT(*) AS total_chunks_800,
  MIN(start_page) AS first_page,
  MAX(end_page) AS last_page,
  COUNTIF(status != '') AS error_chunks
FROM AI.CHUNK_DOCUMENT(
  (
    SELECT
      ref,
      parsed_document
    FROM `${PROJECT_ID}.${BQ_DATASET}.demo_parsed_claims_raw`
  ),
  chunk_size => 800
);

-- Reference Template: Specialized Document AI processor via ML.PROCESS_DOCUMENT
-- (Uncomment after creating a specialized Invoice/Bank Statement processor ID):
-- CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_bank_statement_parser`
-- REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
-- OPTIONS (
--   remote_service_type = 'CLOUD_AI_DOCUMENT_V1',
--   document_processor = 'projects/${PROJECT_ID}/locations/us/processors/YOUR_PROCESSOR_ID'
-- );
-- SELECT * FROM ML.PROCESS_DOCUMENT(
--   MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_bank_statement_parser`,
--   TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_pdf_object_table`
-- );
