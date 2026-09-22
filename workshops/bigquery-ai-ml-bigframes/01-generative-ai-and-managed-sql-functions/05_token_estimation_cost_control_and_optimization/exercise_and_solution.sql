-- ============================================================================
-- Exercise 01.5: Pre-Flight Token Budgeting on BBC News Articles
-- ============================================================================
-- TASK:
-- 1. Select 50 articles from `bq_ai_workshop.v_bbc_articles` where `category = 'tech'`.
-- 2. Use `AI.COUNT_TOKENS` to compute total input tokens if we send the full `article_excerpt`
--    vs. only the first 400 characters (`SUBSTR(article_excerpt, 1, 400)`), and compute the
--    percentage of tokens saved!

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
-- ============================================================================
WITH tech_sample AS (
  SELECT
    article_id,
    article_excerpt,
    SUBSTR(article_excerpt, 1, 400) AS truncated_excerpt
  FROM `bq_ai_workshop.v_bbc_articles`
  WHERE category = 'tech'
  LIMIT 50
),
counts AS (
  SELECT
    AI.COUNT_TOKENS(article_excerpt, connection_id => 'DEFAULT', endpoint => 'gemini-2.5-flash') AS full_tokens,
    AI.COUNT_TOKENS(truncated_excerpt, connection_id => 'DEFAULT', endpoint => 'gemini-2.5-flash') AS short_tokens
  FROM tech_sample
)
SELECT
  SUM(full_tokens) AS total_full_tokens,
  SUM(short_tokens) AS total_short_tokens,
  ROUND((1.0 - SAFE_DIVIDE(SUM(short_tokens), SUM(full_tokens))) * 100.0, 2) AS pct_tokens_saved
FROM counts;
