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
-- Lesson 02.4 Solution: Persistent Python UDF + CLOUD_AI_TRANSLATE_V3
-- Uses `solution_` prefixes so concurrent live runs never collide with `demo_`.
-- ============================================================================

-- 1. Persistent dataset-scoped BigQuery Python UDF (never CREATE TEMP FUNCTION)
CREATE OR REPLACE FUNCTION `${PROJECT_ID}.${BQ_DATASET}.solution_normalize_claim`(
  policy_id STRING,
  claim_id STRING
)
RETURNS STRING
LANGUAGE python
OPTIONS (
  runtime_version = 'python-3.11',
  entry_point = 'normalize_claim'
)
AS r"""
import hashlib
import re

def normalize_claim(policy_id: str, claim_id: str) -> str:
    p = re.sub(r"[^A-Z0-9-]", "", (policy_id or "NOPOL").upper())
    c = re.sub(r"[^A-Z0-9-]", "", (claim_id or "NOCLM").upper())
    sig = hashlib.sha256(f"{p}|{c}".encode("utf-8")).hexdigest()[:8].upper()
    return f"{p}::{c}::{sig}"
""";

-- 2. Apply the persistent Python UDF to insurance_claims_metadata
SELECT
  claim_id,
  policy_id,
  claim_type,
  estimated_repair_usd,
  `${PROJECT_ID}.${BQ_DATASET}.solution_normalize_claim`(policy_id, claim_id) AS canonical_claim_key
FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_metadata`
ORDER BY claim_id
LIMIT 5;

-- 3. Cloud Translation V3 remote model (`roles/cloudtranslate.user` on connection SA)
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_cloud_translate_model`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  remote_service_type = 'CLOUD_AI_TRANSLATE_V3'
);

SELECT
  review_id,
  language_code,
  JSON_VALUE(ml_translate_result, '$.translations[0].translated_text') AS translated_en,
  ml_translate_status
FROM ML.TRANSLATE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.solution_cloud_translate_model`,
  (
    SELECT
      review_id,
      language_code,
      review_text AS text_content
    FROM `${PROJECT_ID}.${BQ_DATASET}.retail_multilingual_reviews`
    WHERE language_code != 'en'
    ORDER BY review_id
    LIMIT 4
  ),
  STRUCT('TRANSLATE_TEXT' AS translate_mode, 'en' AS target_language_code)
);
