-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.5 Solution SQL: End-to-End Multimodal 10-K PDF RAG with Citations
-- Namespace: `solution_03_5_*` (disjoint from `demo_03_5_*`)

-- 1. Embed seeded + parsed 10-K chunks into dedicated solution vector table
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_5_10k_vec` AS
SELECT
  chunk_id,
  ticker,
  section_name,
  start_page,
  end_page,
  content,
  AI.EMBED(content, endpoint => 'text-embedding-005').result AS text_embedding,
  AI.EMBED(content, endpoint => 'gemini-embedding-2').result AS multimodal_embedding
FROM `${PROJECT_ID}.${BQ_DATASET}.sec_filings_parsed`;

-- 2. Also verify GA `AI.PARSE_DOCUMENT` (`raw-docai`) -> `AI.CHUNK_DOCUMENT` chain over `sec_10k_acme_q4.pdf`
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_5_parsed_pdf_chunks` AS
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
  CONCAT('SOL-CHK-', CAST(chunk_id AS STRING)) AS chunk_id,
  start_page,
  end_page,
  content,
  status
FROM AI.CHUNK_DOCUMENT(
  (SELECT ref, parsed_document FROM parsed_10k),
  chunk_size => 500
)
WHERE status = '';

-- 3. Two-Stage Retrieval (VECTOR_SEARCH top-50 -> GA Positional AI.RANK top-5) + Cited AI.GENERATE
WITH stage1 AS (
  SELECT
    base.chunk_id,
    base.ticker,
    base.section_name,
    base.start_page,
    base.end_page,
    base.content,
    distance
  FROM VECTOR_SEARCH(
    TABLE `${PROJECT_ID}.${BQ_DATASET}.solution_03_5_10k_vec`,
    'text_embedding',
    (
      SELECT AI.EMBED(
        'What are Acme FY2025 gross margin gains, inference unit cost savings, and banking DLP safety rules?',
        endpoint => 'text-embedding-005'
      ).result AS query_embedding
    ),
    top_k => 50,
    distance_type => 'COSINE',
    options => '{"use_brute_force": true}'
  )
  LIMIT 50
),
stage2 AS (
  SELECT
    rank,
    ROUND(score, 5) AS rerank_score,
    chunk_id,
    start_page,
    end_page,
    content
  FROM AI.RANK(
    (SELECT chunk_id, start_page, end_page, content FROM stage1 LIMIT 50),
    'content',
    'What are Acme FY2025 gross margin gains, inference unit cost savings, and banking DLP safety rules?',
    model => 'semantic-ranker-default@latest',
    top_n => 5
  )
),
context_block AS (
  SELECT
    STRING_AGG(
      FORMAT('[%s | p.%d-%d] %s', chunk_id, start_page, end_page, content),
      '\n\n'
      ORDER BY rank ASC
    ) AS cited_context
  FROM stage2
)
SELECT
  AI.GENERATE(
    CONCAT(
      'Synthesize an executive equity research brief strictly grounded in the excerpts below. Cite chunk_id and page numbers.\n\n',
      cited_context
    ),
    endpoint => 'gemini-3.8-flash',
    output_schema => 'answer STRING, citations ARRAY<STRING>, confidence FLOAT64'
  ) AS grounded_brief
FROM context_block;
