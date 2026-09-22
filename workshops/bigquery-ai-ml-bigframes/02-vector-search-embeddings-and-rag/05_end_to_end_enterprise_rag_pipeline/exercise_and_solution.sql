-- ============================================================================
-- Exercise 02.5: Automated Support Ticket Resolution RAG Pipeline
-- ============================================================================
-- TASK:
-- Retrieve the top 2 matching KB articles for every row in `bq_ai_workshop.support_tickets`
-- and use `AI.GENERATE` with `output_schema => 'draft_reply STRING, cited_kb_ids ARRAY<STRING>'`
-- to generate a grounded customer support reply for all 5 tickets!

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
-- ============================================================================
WITH ticket_retrieval AS (
  SELECT
    query.ticket_id,
    query.ticket_text,
    base.doc_id,
    base.title,
    base.body,
    distance
  FROM VECTOR_SEARCH(
    (SELECT doc_id, title, body, body_embedding.result AS embedding FROM `bq_ai_workshop.kb_articles_autonomous`),
    'embedding',
    (SELECT ticket_id, ticket_text, AI.EMBED(ticket_text, connection_id => 'DEFAULT', endpoint => 'text-embedding-005').result AS q_vec FROM `bq_ai_workshop.support_tickets`),
    'q_vec',
    top_k => 2,
    distance_type => 'COSINE',
    options => '{"use_brute_force": true}'
  )
),
grouped_context AS (
  SELECT
    ticket_id,
    ANY_VALUE(ticket_text) AS ticket_text,
    STRING_AGG(CONCAT('[', doc_id, '] ', title, ': ', body), '\n' ORDER BY distance ASC) AS kb_context
  FROM ticket_retrieval
  GROUP BY ticket_id
)
SELECT
  ticket_id,
  ticket_text,
  AI.GENERATE(
    CONCAT('Draft a concise engineer response using only these KB docs:\n', kb_context, '\nTicket: ', ticket_text),
    connection_id => 'DEFAULT',
    endpoint => 'gemini-2.5-flash',
    output_schema => 'draft_reply STRING, cited_kb_ids ARRAY<STRING>'
  ) AS grounded_support_reply
FROM grouped_context;
