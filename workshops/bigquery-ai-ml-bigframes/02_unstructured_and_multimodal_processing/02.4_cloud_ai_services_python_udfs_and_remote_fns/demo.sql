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
-- Lesson 02.4 Demo: Cloud AI Services, Persistent Python UDFs & Remote Functions
-- Vertical: Insurance Claims, Financial Filings & Media
-- NOTE: BigQuery does NOT support `CREATE TEMP FUNCTION ... LANGUAGE python`;
--       Python UDFs MUST be persistent dataset-scoped routines.
-- ============================================================================

-- 1. Remote ML.TRANSLATE via CLOUD_AI_TRANSLATE_V3 (uses connection SA with roles/cloudtranslate.user;
--    contrast with inline GA AI.TRANSLATE in Lesson 01.3 which uses end-user credentials)
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_cloud_translate_model`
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
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_cloud_translate_model`,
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

-- 2. Cloud Natural Language sentiment analysis via CLOUD_AI_NATURAL_LANGUAGE_V1 + ML.UNDERSTAND_TEXT
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_cloud_nl_model`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  remote_service_type = 'CLOUD_AI_NATURAL_LANGUAGE_V1'
);

SELECT
  claim_id,
  claim_type,
  SAFE_CAST(JSON_VALUE(ml_understand_text_result, '$.document_sentiment.score') AS FLOAT64) AS sentiment_score,
  SAFE_CAST(JSON_VALUE(ml_understand_text_result, '$.document_sentiment.magnitude') AS FLOAT64) AS sentiment_magnitude,
  ml_understand_text_status
FROM ML.UNDERSTAND_TEXT(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_cloud_nl_model`,
  (
    SELECT
      claim_id,
      claim_type,
      adjuster_summary AS text_content
    FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_metadata`
    ORDER BY claim_id
    LIMIT 5
  ),
  STRUCT('ANALYZE_SENTIMENT' AS nlu_option)
);

-- 3. Speech-to-Text V2 remote model + Object Table over call-center WAV recordings
CREATE OR REPLACE EXTERNAL TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_claims_audio_objects`
WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  object_metadata = 'SIMPLE',
  uris = ['gs://${GCS_BUCKET}/multimodal_samples/audio/*.wav']
);

CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_cloud_speech_model`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (
  remote_service_type = 'CLOUD_AI_SPEECH_TO_TEXT_V2'
);

SELECT
  uri,
  ml_transcribe_result,
  ml_transcribe_status
FROM ML.TRANSCRIBE(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_cloud_speech_model`,
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_claims_audio_objects`,
  recognition_config => (JSON '{"autoDecodingConfig": {}, "languageCodes": ["en-US"], "model": "chirp"}')
);

-- 4. Persistent dataset-scoped BigQuery Python UDF (NEVER `CREATE TEMP FUNCTION`)
CREATE OR REPLACE FUNCTION `${PROJECT_ID}.${BQ_DATASET}.demo_normalize_claim`(raw_claim STRING)
RETURNS STRING
LANGUAGE python
OPTIONS (
  runtime_version = 'python-3.11',
  entry_point = 'normalize_claim'
)
AS r"""
import hashlib
import re

# Triple-quoted Python body with comments and punctuation (handled safely by bq_dry_run.py)
def normalize_claim(raw_claim: str) -> str:
    if not raw_claim:
        return "UNKNOWN-0000"
    cleaned = re.sub(r"[^A-Za-z0-9-]+", "_", raw_claim.strip().upper())[:48]
    digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:6].upper()
    return f"{cleaned}-{digest}"
""";

-- 5. Invoke the persistent Python UDF directly in GoogleSQL over insurance claims
SELECT
  claim_id,
  policy_id,
  `${PROJECT_ID}.${BQ_DATASET}.demo_normalize_claim`(CONCAT(policy_id, '::', claim_id)) AS normalized_claim_key,
  estimated_repair_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.insurance_claims_metadata`
ORDER BY claim_id
LIMIT 5;

-- Reference Template: Cloud Run Remote Function (for external APIs, custom binaries, or Object Table HTTP workers)
-- (Uncomment after deploying a Cloud Run service and granting roles/run.invoker to the connection SA):
-- CREATE OR REPLACE FUNCTION `${PROJECT_ID}.${BQ_DATASET}.demo_remote_pdf_stamp`(access_url_json JSON)
-- RETURNS STRING
-- REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
-- OPTIONS (
--   endpoint = 'https://bq-multimodal-worker-uc.a.run.app/inspect',
--   max_batching_rows = 25
-- );
