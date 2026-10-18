-- ============================================================================
-- Reference Solution (03_managed_ai_functions_if_classify_score_agg)
-- ============================================================================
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
    ['Monetary Policy', 'M&A / Corporate', 'Trade & Regulation']
  ) AS macro_theme,
  COUNT(*) AS article_count,
  AI.AGG(
    CONCAT(title, ': ', article_excerpt),
    'Summarize the key market takeaways across these articles in 2 bullet points.'
  ) AS executive_briefing
FROM sampled_articles
WHERE AI.IF(
  ('The article discusses corporate mergers, central bank interest rates, or economic policy: ', article_excerpt)
)
GROUP BY macro_theme;
