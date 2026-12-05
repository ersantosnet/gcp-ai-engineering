-- Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
-- SPDX-License-Identifier: Apache-2.0
--
-- Lesson 03.4 Demo SQL: VECTOR_SEARCH, Hybrid AI.SEARCH & Two-Stage GA AI.RANK
-- Vertical: Capital Markets & Equity Research
-- Namespace: `demo_03_4_*` (disjoint from `solution_03_4_*`)

-- 1. Build embedded capital markets research corpus combining 10-K filings + BBC business news
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_research_vec` AS
WITH bbc_slice AS (
  SELECT
    article_id AS doc_id,
    'MARKET' AS ticker,
    category AS section_name,
    CONCAT(title, ': ', SUBSTR(article_excerpt, 1, 500)) AS body_text
  FROM `${PROJECT_ID}.${BQ_DATASET}.v_bbc_articles`
  WHERE category = 'business'
  LIMIT 35
),
combined AS (
  SELECT doc_id, ticker, section_name, body_text
  FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`
  UNION ALL
  SELECT doc_id, ticker, section_name, body_text
  FROM bbc_slice
)
SELECT
  doc_id,
  ticker,
  section_name,
  body_text,
  AI.EMBED(body_text, endpoint => 'text-embedding-005').result AS content_embedding
FROM combined;

-- Production reference DDL (>= 5,000 rows required by BigQuery for IVF/TREE_AH vector indexes;
-- see Lesson 03.3 for the live 5,050-row IVF + TREE_AH build; smaller corpora use exact search):
-- CREATE OR REPLACE VECTOR INDEX demo_03_4_vec_idx
-- ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_research_vec`(content_embedding)
-- STORING(ticker, section_name)
-- OPTIONS (index_type = 'IVF', distance_type = 'COSINE');

CREATE SEARCH INDEX IF NOT EXISTS demo_03_4_lex_idx
ON `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_research_vec`(body_text)
OPTIONS (analyzer = 'LOG_ANALYZER');

-- 2. Ground-truth exact VECTOR_SEARCH (`use_brute_force: true`) vs. tunable ANN (`fraction_lists_to_search`)
SELECT
  base.doc_id,
  base.ticker,
  base.section_name,
  ROUND(distance, 5) AS cosine_distance
FROM VECTOR_SEARCH(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_research_vec`,
  'content_embedding',
  (
    SELECT AI.EMBED(
      'What drove ACME Q4 gross margin expansion and Multimodal AI revenue growth?',
      endpoint => 'text-embedding-005'
    ).result AS query_embedding
  ),
  top_k => 10,
  distance_type => 'COSINE',
  options => '{"use_brute_force": true}'
)
ORDER BY cosine_distance ASC
LIMIT 10;

-- 3. Single-Query Hybrid Retrieval (VECTOR_SEARCH + Lexical SEARCH via RRF) -> Top-50 Cap -> GA AI.RANK Top-5
-- Empirically verified positional AI.RANK signature:
--   AI.RANK((SELECT ... LIMIT 50), 'content_col', 'query text', model => 'semantic-ranker-default@latest', top_n => 5)
WITH vector_hits AS (
  SELECT
    base.doc_id,
    base.ticker,
    base.section_name,
    base.body_text,
    distance,
    ROW_NUMBER() OVER (ORDER BY distance ASC) AS vec_rank
  FROM VECTOR_SEARCH(
    TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_research_vec`,
    'content_embedding',
    (
      SELECT AI.EMBED(
        'What drove ACME Q4 gross margin expansion and Multimodal AI revenue growth?',
        endpoint => 'text-embedding-005'
      ).result AS query_embedding
    ),
    top_k => 50,
    distance_type => 'COSINE',
    -- Use '{"fraction_lists_to_search": 0.15}' on >=5,000-row IVF/TREE_AH indexed tables (Lesson 03.3)
    options => '{"use_brute_force": true}'
  )
),
lexical_hits AS (
  SELECT
    doc_id,
    ROW_NUMBER() OVER (ORDER BY doc_id ASC) AS lex_rank
  FROM `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_research_vec`
  WHERE SEARCH(body_text, 'ACME OR margin OR Multimodal')
),
hybrid_candidates AS (
  SELECT
    v.doc_id,
    v.ticker,
    v.section_name,
    v.body_text,
    ROUND(v.distance, 5) AS vector_distance,
    ROUND(
      (1.0 / (60 + v.vec_rank)) + IF(l.lex_rank IS NOT NULL, 1.0 / (60 + l.lex_rank), 0.0),
      6
    ) AS rrf_score
  FROM vector_hits AS v
  LEFT JOIN lexical_hits AS l
    ON v.doc_id = l.doc_id
  ORDER BY rrf_score DESC
  LIMIT 50
)
SELECT
  rank,
  ROUND(score, 5) AS rerank_score,
  doc_id,
  ticker,
  section_name,
  body_text
FROM AI.RANK(
  (SELECT doc_id, ticker, section_name, body_text FROM hybrid_candidates LIMIT 50),
  'body_text',
  'What drove ACME Q4 gross margin expansion and Multimodal AI revenue growth?',
  model => 'semantic-ranker-default@latest',
  top_n => 5
)
ORDER BY rank ASC;

-- 4. Separate Autonomous-Embedding Table + `AI.SEARCH` (strictly requires autonomous embedding or AI INDEX)
CREATE OR REPLACE TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_filings_auto_search` (
  doc_id STRING,
  ticker STRING,
  section_name STRING,
  body_text STRING,
  body_embedding STRUCT<result ARRAY<FLOAT64>, status STRING>
    GENERATED ALWAYS AS (
      AI.EMBED(
        body_text,
        connection_id => '${PROJECT_ID}.${BQ_LOCATION}.${BQ_CONNECTION}',
        endpoint => 'text-embedding-005'
      )
    ) STORED OPTIONS (asynchronous = TRUE)
);

INSERT INTO `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_filings_auto_search` (
  doc_id, ticker, section_name, body_text
)
SELECT doc_id, ticker, section_name, body_text
FROM `${PROJECT_ID}.${BQ_DATASET}.capital_markets_filings`;

SELECT
  base.doc_id,
  base.ticker,
  base.section_name,
  distance
FROM AI.SEARCH(
  TABLE `${PROJECT_ID}.${BQ_DATASET}.demo_03_4_filings_auto_search`,
  'body_text',
  'Cloud DLP PII redaction and Model Armor security risks',
  top_k => 5
)
ORDER BY distance ASC
LIMIT 5;
