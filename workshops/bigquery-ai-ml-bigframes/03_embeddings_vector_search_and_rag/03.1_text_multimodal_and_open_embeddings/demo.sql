-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.1 Demo SQL: Text, Multimodal & Open-Model Embeddings in BigQuery
-- Vertical: Capital Markets & Equity Research
-- Namespace: `demo_03_1_*` (disjoint from `solution_03_1_*` for safe parallel runs)

-- 1. Scalar AI.EMBED with canonical `text-embedding-005` and unified `gemini-embedding-2`
-- Note: Omit `connection_id` so BigQuery delegates end-user credentials automatically.
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_1_filings_embeddings` AS
WITH embedded AS (
  SELECT
    doc_id,
    ticker,
    filing_type,
    section_name,
    body_text,
    AI.EMBED(body_text, endpoint => 'text-embedding-005') AS text_emb,
    AI.EMBED(body_text, endpoint => 'gemini-embedding-2') AS unified_emb
  FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
)
SELECT
  doc_id,
  ticker,
  filing_type,
  section_name,
  body_text,
  text_emb.result AS text_embedding_005,
  text_emb.status AS text_embed_status,
  ARRAY_LENGTH(text_emb.result) AS text_dim,
  unified_emb.result AS gemini_embedding_2,
  unified_emb.status AS unified_embed_status,
  ARRAY_LENGTH(unified_emb.result) AS unified_dim
FROM embedded
WHERE text_emb.status = ''
  AND unified_emb.status = '';

-- 2. Register an explicit Vertex AI Remote Embedding Model for TVF batch calls
CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_03_1_text_embed_model`
REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
OPTIONS (ENDPOINT = 'text-embedding-005');

-- 3. AI.GENERATE_EMBEDDING TVF with task_type and Matryoshka dimensionality
-- Note: TVF `AI.GENERATE_EMBEDDING` outputs column `embedding` (unlike scalar `AI.EMBED(...).result`).
SELECT
  article_id,
  category,
  title,
  ARRAY_LENGTH(embedding) AS embedding_dim,
  status
FROM AI.GENERATE_EMBEDDING(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_03_1_text_embed_model`,
  (
    SELECT
      article_id,
      category,
      title,
      CONCAT(title, ': ', SUBSTR(article_excerpt, 1, 500)) AS content
    FROM `${PROJECT_ID}.${BQ_DATASET}.v_bbc_articles`
    WHERE category = 'business'
    LIMIT 10
  ),
  STRUCT('RETRIEVAL_DOCUMENT' AS task_type, 768 AS output_dimensionality)
)
WHERE status = ''
LIMIT 10;

-- 4. ML.GENERATE_EMBEDDING TVF with flattened ARRAY<FLOAT64> output
SELECT
  doc_id,
  ticker,
  ARRAY_LENGTH(ml_generate_embedding_result) AS embedding_dim,
  ml_generate_embedding_status
FROM ML.GENERATE_EMBEDDING(
  MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_03_1_text_embed_model`,
  (
    SELECT
      doc_id,
      ticker,
      body_text AS content
    FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
  ),
  STRUCT(TRUE AS flatten_json_output, 'RETRIEVAL_DOCUMENT' AS task_type)
)
LIMIT 10;

-- 5. Multimodal ObjectRef embedding over earnings chart (`gemini-embedding-2` & `multimodalembedding@001`)
SELECT
  'earnings_revenue_chart' AS asset_label,
  ARRAY_LENGTH(
    AI.EMBED(
      OBJ.MAKE_REF(
        'gs://${GCS_BUCKET}/multimodal_samples/images/earnings_revenue_chart.png',
        '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'
      ),
      endpoint => 'gemini-embedding-2'
    ).result
  ) AS gemini_embedding_2_dim,
  ARRAY_LENGTH(
    AI.EMBED(
      OBJ.MAKE_REF(
        'gs://${GCS_BUCKET}/multimodal_samples/images/earnings_revenue_chart.png',
        '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'
      ),
      endpoint => 'multimodalembedding@001'
    ).result
  ) AS multimodal_001_dim;

-- 6. Compare ML.DISTANCE metrics (COSINE vs. EUCLIDEAN vs. MANHATTAN) against an analyst query
-- Note: `ML.DISTANCE` supports 'COSINE', 'EUCLIDEAN', and 'MANHATTAN' ('DOT_PRODUCT' applies to VECTOR_SEARCH / CREATE VECTOR INDEX).
WITH query_vec AS (
  SELECT
    AI.EMBED(
      'Gross margin expansion, Adjusted EBITDA growth, and lower inference unit costs',
      endpoint => 'text-embedding-005'
    ).result AS q_emb
)
SELECT
  f.doc_id,
  f.section_name,
  ROUND(ML.DISTANCE(q.q_emb, f.text_embedding_005, 'COSINE'), 5) AS cosine_distance,
  ROUND(ML.DISTANCE(q.q_emb, f.text_embedding_005, 'EUCLIDEAN'), 5) AS l2_distance,
  ROUND(ML.DISTANCE(q.q_emb, f.text_embedding_005, 'MANHATTAN'), 5) AS manhattan_distance,
  RANK() OVER (ORDER BY ML.DISTANCE(q.q_emb, f.text_embedding_005, 'COSINE') ASC) AS cosine_rank,
  RANK() OVER (ORDER BY ML.DISTANCE(q.q_emb, f.text_embedding_005, 'EUCLIDEAN') ASC) AS l2_rank
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_03_1_filings_embeddings` AS f
CROSS JOIN query_vec AS q
ORDER BY cosine_distance ASC
LIMIT 10;

-- Reference DDL patterns for Open MaaS (`embeddinggemma-300m`) and Sovereign ONNX/TensorFlow:
-- CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_03_1_open_gemma_embed`
-- REMOTE WITH CONNECTION `${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}`
-- OPTIONS (ENDPOINT = 'embeddinggemma-300m');
--
-- CREATE OR REPLACE MODEL `${PROJECT_ID}.${BQ_DATASET}.demo_03_1_onnx_embed`
-- OPTIONS (MODEL_TYPE = 'ONNX', MODEL_PATH = 'gs://${GCS_BUCKET}/models/bge_small.onnx');
