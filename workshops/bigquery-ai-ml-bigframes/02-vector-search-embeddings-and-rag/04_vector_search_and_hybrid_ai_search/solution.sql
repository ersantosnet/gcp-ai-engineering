-- ============================================================================
-- Reference Solution (04_vector_search_and_hybrid_ai_search)
-- ============================================================================
-- ============================================================================
WITH ticket_queries AS (
  SELECT
    ticket_id,
    product_area,
    AI.EMBED(ticket_text, endpoint => 'text-embedding-005').result AS ticket_vec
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
