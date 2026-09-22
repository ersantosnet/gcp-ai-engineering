-- ============================================================================
-- Exercise 01.3: Semantic News Triage with AI.IF, AI.CLASSIFY, and AI.AGG
-- ============================================================================
-- TASK:
-- Query 20 articles from `bq_ai_workshop.v_bbc_articles`:
-- 1. Filter with `WHERE AI.IF(article_excerpt, 'mentions corporate mergers, central banks, or economic policy')`
-- 2. Classify each matching article with `AI.CLASSIFY` into `['Monetary Policy', 'M&A / Corporate', 'Trade & Regulation']`
-- 3. Aggregate with `AI.AGG` to produce a briefing per category.

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
-- ============================================================================
WITH sampled_articles AS (
  SELECT article_id, title, article_excerpt
  FROM `bq_ai_workshop.v_bbc_articles`
  WHERE category = 'business'
  LIMIT 20
)
SELECT
  AI.CLASSIFY(
    article_excerpt,
    ['Monetary Policy', 'M&A / Corporate', 'Trade & Regulation'],
    connection_id => 'DEFAULT'
  ) AS macro_theme,
  COUNT(*) AS article_count,
  AI.AGG(
    CONCAT(title, ': ', article_excerpt),
    'Summarize the key market takeaways across these articles in 2 bullet points.',
    connection_id => 'DEFAULT'
  ) AS executive_briefing
FROM sampled_articles
WHERE AI.IF(
  article_excerpt,
  'The article discusses corporate mergers, central bank interest rates, or economic policy',
  connection_id => 'DEFAULT'
)
GROUP BY macro_theme;
