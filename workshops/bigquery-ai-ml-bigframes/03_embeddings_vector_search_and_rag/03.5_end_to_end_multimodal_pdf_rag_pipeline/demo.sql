-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.5 Demo SQL: End-to-End Multimodal 10-K PDF RAG Pipeline
-- Vertical: Capital Markets & Equity Research
-- Namespace: `demo_03_5_*` (disjoint from `solution_03_5_*`)

-- 1. Parse `sec_10k_acme_q4.pdf` with GA `AI.PARSE_DOCUMENT` (`raw-docai`) -> `AI.CHUNK_DOCUMENT`
-- Note: `raw-docai` is strictly required for `AI.CHUNK_DOCUMENT` (never `layout-v1`).
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_5_10k_chunks` AS
WITH parsed_10k AS (
  SELECT
    OBJ.MAKE_REF(
      'gs://${GCS_BUCKET}/multimodal_samples/pdfs/sec_10k_acme_q4.pdf',
      '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'
    ) AS ref,
    AI.PARSE_DOCUMENT(
      OBJ.MAKE_REF(
        'gs://${GCS_BUCKET}/multimodal_samples/pdfs/sec_10k_acme_q4.pdf',
        '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}'
      ),
      connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
      options => JSON '{"schema": "raw-docai"}'
    ) AS parsed_document
)
SELECT
  CONCAT('PDF-CHK-', CAST(chunk_id AS STRING)) AS chunk_id,
  'ACME' AS ticker,
  start_page,
  end_page,
  content,
  status
FROM AI.CHUNK_DOCUMENT(
  (SELECT ref, parsed_document FROM parsed_10k),
  chunk_size => 500
)
WHERE status = ''
  AND content IS NOT NULL
  AND LENGTH(TRIM(content)) > 0;

-- 2. Embed chunks with `text-embedding-005` + `gemini-embedding-2` and create VECTOR INDEX
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_5_10k_chunks_vec` AS
SELECT
  chunk_id,
  ticker,
  start_page,
  end_page,
  content,
  AI.EMBED(content, endpoint => 'text-embedding-005').result AS text_embedding,
  AI.EMBED(content, endpoint => 'gemini-embedding-2').result AS multimodal_embedding
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_03_5_10k_chunks`;

-- Production-scale reference DDL: BigQuery requires >= 5,000 rows for IVF/TREE_AH vector indexes
-- (see Lesson 03.3 for the live 5,050-row build). Single-filing corpora use exact VECTOR_SEARCH directly:
-- CREATE OR REPLACE VECTOR INDEX demo_03_5_10k_vec_idx
-- ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_5_10k_chunks_vec`(text_embedding)
-- STORING(ticker, start_page, end_page)
-- OPTIONS (index_type = 'IVF', distance_type = 'COSINE');

-- 3. Two-Stage Retrieval (VECTOR_SEARCH top-50 -> GA Positional AI.RANK top-5)
-- In production Python orchestration (`demo.py`), retrieved chunks pass through
-- Cloud DLP v2 STRICTLY BEFORE Regional Model Armor prior to `AI.GENERATE`.
WITH stage1_candidates AS (
  SELECT
    base.chunk_id,
    base.ticker,
    base.start_page,
    base.end_page,
    base.content,
    distance
  FROM VECTOR_SEARCH(
    TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_5_10k_chunks_vec`,
    'text_embedding',
    (
      SELECT AI.EMBED(
        'What were Acme FY2025 total revenue, gross margin expansion, and Q4 Multimodal AI revenue?',
        endpoint => 'text-embedding-005'
      ).result AS query_embedding
    ),
    top_k => 50,
    distance_type => 'COSINE',
    options => '{"use_brute_force": true}'
  )
  LIMIT 50
),
stage2_reranked AS (
  SELECT
    rank,
    ROUND(score, 5) AS rerank_score,
    chunk_id,
    start_page,
    end_page,
    content
  FROM AI.RANK(
    (SELECT chunk_id, start_page, end_page, content FROM stage1_candidates LIMIT 50),
    'content',
    'What were Acme FY2025 total revenue, gross margin expansion, and Q4 Multimodal AI revenue?',
    model => 'semantic-ranker-default@latest',
    top_n => 5
  )
),
context_window AS (
  SELECT
    STRING_AGG(
      FORMAT('[%s | p.%d-%d] %s', chunk_id, start_page, end_page, content),
      '\n\n'
      ORDER BY rank ASC
    ) AS grounded_context
  FROM stage2_reranked
)
SELECT
  AI.GENERATE(
    CONCAT(
      'You are an institutional equity research analyst. Answer strictly from the cited 10-K excerpts below and include page citations.\n\n',
      'Question: What were Acme FY2025 total revenue, gross margin expansion, and Q4 Multimodal AI revenue?\n\n',
      'Excerpts:\n',
      grounded_context
    ),
    endpoint => 'gemini-3.8-flash',
    output_schema => 'answer STRING, citations ARRAY<STRING>, grounded BOOL'
  ) AS rag_synthesis
FROM context_window;
