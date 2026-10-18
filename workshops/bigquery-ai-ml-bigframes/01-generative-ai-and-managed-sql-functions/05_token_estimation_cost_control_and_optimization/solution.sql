-- ============================================================================
-- Reference Solution (05_token_estimation_cost_control_and_optimization)
-- ============================================================================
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
    AI.COUNT_TOKENS(article_excerpt, endpoint => 'gemini-3.8-flash') AS full_tokens,
    AI.COUNT_TOKENS(truncated_excerpt, endpoint => 'gemini-3.8-flash') AS short_tokens
  FROM tech_sample
)
SELECT
  SUM(full_tokens) AS total_full_tokens,
  SUM(short_tokens) AS total_short_tokens,
  ROUND((1.0 - SAFE_DIVIDE(SUM(short_tokens), SUM(full_tokens))) * 100.0, 2) AS pct_tokens_saved
FROM counts;
