-- ============================================================================
-- Exercise 02.4: Batch Multi-Query VECTOR_SEARCH Joining Support Tickets to Articles
-- ============================================================================
-- TASK:
-- Embed all 5 rows of `bq_ai_workshop.support_tickets` in a subquery and pass that subquery
-- into `VECTOR_SEARCH` against `bq_ai_workshop.bbc_article_embeddings` with `top_k => 2`
-- so BigQuery finds the top 2 nearest articles for all 5 tickets in a single parallel batch!

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
-- ============================================================================
WITH ticket_queries AS (
  SELECT
    ticket_id,
    product_area,
    AI.EMBED(ticket_text, connection_id => 'DEFAULT', endpoint => 'text-embedding-005').result AS ticket_vec
  FROM `bq_ai_workshop.support_tickets`
)
SELECT
  query.ticket_id,
  query.product_area,
  base.article_id,
  base.title AS matched_article_title,
  ROUND(distance, 4) AS cosine_distance
FROM VECTOR_SEARCH(
  TABLE `bq_ai_workshop.bbc_article_embeddings`,
  'embedding',
  TABLE ticket_queries,
  'ticket_vec',
  top_k => 2,
  distance_type => 'COSINE',
  options => '{"use_brute_force": true}'
)
ORDER BY query.ticket_id, cosine_distance ASC;
