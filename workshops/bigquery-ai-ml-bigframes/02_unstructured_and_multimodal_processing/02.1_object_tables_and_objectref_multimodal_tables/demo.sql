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
-- Lesson 02.1 Demo: BigLake Object Tables & ObjectRef Multimodal Tables
-- Vertical: Insurance Claims, Financial Filings & Media
-- NOTE: Never alias an Object Table `AS ref` (shadows built-in `ref` column!).
-- ============================================================================

-- 1. Create a BigLake Object Table over Tier 2 public Cymbal Pets product images
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_cymbal_pet_images`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png']
);

-- 2. Query the Object Table with a distinct alias (`AS product_obj`, NEVER `AS ref`)
--    Demonstrates OBJ.GET_ACCESS_URL (30m..6h ObjectRefRuntime) and OBJ.GET_READ_URL (45-min expiry)
SELECT
  product_obj.uri,
  product_obj.content_type,
  product_obj.size,
  product_obj.updated,
  OBJ.GET_ACCESS_URL(product_obj.ref, 'r', INTERVAL 1 HOUR) AS runtime_access_json,
  OBJ.GET_READ_URL(product_obj.ref) AS studio_read_url_45m
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_cymbal_pet_images` AS product_obj
ORDER BY product_obj.uri
LIMIT 5;

-- 3. On-the-fly wildcard folder discovery via OBJ.LIST (no external table DDL required)
SELECT
  listed.uri,
  OBJ.FETCH_METADATA(listed.ref) AS hydrated_ref
FROM OBJ.LIST('gs://cloud-samples-data/bigquery/tutorials/cymbal-pets/images/*.png') AS listed
ORDER BY listed.uri
LIMIT 5;

-- 4. Build a standard multimodal table grouping multi-attachment claim assets into ARRAY<ObjectRef>
--    and comparing delegated (authorizer) vs. VPC-SC direct (no authorizer) references
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_claim_multimodal_packets` AS
SELECT
  claim_table.policy_id,
  claim_table.claim_type,
  MAX(claim_table.estimated_repair_usd) AS estimated_repair_usd,
  COUNT(*) AS attachment_count,
  ARRAY_AGG(
    OBJ.FETCH_METADATA(
      OBJ.MAKE_REF(
        claim_table.asset_uri,
        '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'
      )
    )
    ORDER BY claim_table.mime_type
  ) AS delegated_attachments,
  ARRAY_AGG(
    OBJ.MAKE_REF(claim_table.asset_uri)
    ORDER BY claim_table.mime_type
  ) AS vpc_sc_direct_attachments
FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_metadata` AS claim_table
GROUP BY claim_table.policy_id, claim_table.claim_type;

-- 5. Inspect hydrated ObjectRef metadata from the standard multimodal table
SELECT
  packet.policy_id,
  packet.claim_type,
  packet.estimated_repair_usd,
  packet.attachment_count,
  att.uri AS attachment_uri,
  JSON_VALUE(att.details, '$.gcs_metadata.content_type') AS gcs_content_type,
  SAFE_CAST(JSON_VALUE(att.details, '$.gcs_metadata.size') AS INT64) AS gcs_size_bytes
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_claim_multimodal_packets` AS packet,
  UNNEST(packet.delegated_attachments) AS att
ORDER BY packet.policy_id, attachment_uri
LIMIT 10;
