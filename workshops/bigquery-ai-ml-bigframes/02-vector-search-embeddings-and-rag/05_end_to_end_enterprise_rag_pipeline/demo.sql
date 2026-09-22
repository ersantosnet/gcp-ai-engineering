-- ============================================================================
-- Sub-Module 02.5: End-to-End Enterprise RAG Pipeline in Pure BigQuery SQL
-- ============================================================================

WITH user_questions AS (
  SELECT
    'Q-101' AS question_id,
    'How should I choose between TREE_AH and IVF vector indexes, and how do I Forecast without training a model?' AS user_question
),
retrieved_chunks AS (
  SELECT
    query.question_id,
    query.user_question,
    base.doc_id,
    base.title,
    base.body,
    ROUND(distance, 4) AS cosine_distance
  FROM VECTOR_SEARCH(
    (
      SELECT
        doc_id,
        title,
        body,
        body_embedding.result AS embedding
      FROM `bq_ai_workshop.kb_articles_autonomous`
    ),
    'embedding',
    (
      SELECT
        question_id,
        user_question,
        AI.EMBED(user_question, connection_id => 'DEFAULT', endpoint => 'text-embedding-005').result AS q_vec
      FROM user_questions
    ),
    'q_vec',
    top_k => 3,
    distance_type => 'COSINE',
    options => '{"use_brute_force": true}'
  )
),
assembled_prompt AS (
  SELECT
    question_id,
    ANY_VALUE(user_question) AS user_question,
    STRING_AGG(
      CONCAT('[Source ', doc_id, ' - ', title, ']: ', body),
      '\n\n'
      ORDER BY cosine_distance ASC
    ) AS retrieved_context
  FROM retrieved_chunks
  GROUP BY question_id
)
SELECT
  question_id,
  user_question,
  retrieved_context,
  AI.GENERATE(
    CONCAT(
      'You are a Google Cloud Principal Architect. Answer the user question strictly using the retrieved sources below.\n\n',
      'QUESTION: ', user_question, '\n\n',
      'RETRIEVED SOURCES:\n', retrieved_context
    ),
    connection_id => 'DEFAULT',
    endpoint => 'gemini-2.5-flash',
    output_schema => 'grounded_answer STRING, cited_source_ids ARRAY<STRING>, unanswerable_from_context BOOL'
  ) AS rag_response
FROM assembled_prompt;
