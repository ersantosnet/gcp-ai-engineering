-- ============================================================================
-- Exercise 02.2: Ticket-to-Knowledge-Base Matching with AI.SIMILARITY
-- ============================================================================
-- TASK:
-- Cross-join `bq_ai_workshop.support_tickets` (5 rows) with `bq_ai_workshop.kb_articles_autonomous`
-- (3 rows) and rank the top matching KB article for each ticket using `AI.SIMILARITY`.

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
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
      connection_id => 'DEFAULT',
      endpoint => 'text-embedding-005'
    ),
    4
  ) AS similarity_score
FROM `bq_ai_workshop.support_tickets` AS t
CROSS JOIN `bq_ai_workshop.kb_articles_autonomous` AS kb
QUALIFY ROW_NUMBER() OVER (PARTITION BY t.ticket_id ORDER BY similarity_score DESC) = 1
ORDER BY t.ticket_id;
