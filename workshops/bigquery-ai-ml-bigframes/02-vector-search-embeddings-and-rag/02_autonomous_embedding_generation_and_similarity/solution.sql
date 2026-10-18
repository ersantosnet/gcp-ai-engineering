-- ============================================================================
-- Reference Solution (02_autonomous_embedding_generation_and_similarity)
-- ============================================================================
-- ============================================================================
SELECT
  t.ticket_id,
  t.product_area,
  kb.doc_id AS matched_kb_id,
  kb.title AS matched_kb_title,
  ROUND(
    AI.SIMILARITY(
      t.ticket_text,
      kb.body,
      endpoint => 'text-embedding-005'
    ),
    4
  ) AS similarity_score
FROM `bq_ai_workshop.support_tickets` AS t
CROSS JOIN `bq_ai_workshop.kb_articles_autonomous` AS kb
QUALIFY ROW_NUMBER() OVER (PARTITION BY t.ticket_id ORDER BY similarity_score DESC) = 1
ORDER BY t.ticket_id;
