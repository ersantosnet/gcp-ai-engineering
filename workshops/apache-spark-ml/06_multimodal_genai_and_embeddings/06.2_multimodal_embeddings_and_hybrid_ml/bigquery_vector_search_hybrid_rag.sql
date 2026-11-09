-- =============================================================================
-- Lesson 06.2 — BigQuery VECTOR_SEARCH, ML.GENERATE_EMBEDDING & Hybrid RAG SQL
-- Target Dataset : `my-project-id.spark_ml_workshop`
-- Active Models  : `gemini-embedding-2` (768-D multimodal) & `gemini-3.8-flash`
-- =============================================================================

-- 1. Create an IVF Cosine Vector Index over 768-D L2-normalized gemini-embedding-2 vectors
CREATE VECTOR INDEX IF NOT EXISTS multimodal_incident_ivf_idx
ON `my-project-id.spark_ml_workshop.multimodal_incident_embeddings`(embedding_768d)
OPTIONS(
  index_type = 'IVF',
  distance_type = 'COSINE',
  ivf_options = '{"num_lists": 100}'
);

-- 2. Embed a retrieval query with gemini-embedding-2 and execute top-k VECTOR_SEARCH
WITH query_vec AS (
  SELECT
    ml_generate_embedding_result AS q_embedding
  FROM
    ML.GENERATE_EMBEDDING(
      MODEL `my-project-id.spark_ml_workshop.gemini_embedding_2_model`,
      (SELECT 'L4 GPU NCCL ring timeout and thermal anomaly on partition 19' AS content),
      STRUCT(
        TRUE AS flatten_json_output,
        'RETRIEVAL_QUERY' AS task_type,
        768 AS output_dimensionality
      )
    )
)
SELECT
  base.incident_id,
  base.service_name,
  base.severity_tier,
  base.sanitized_note,
  distance AS cosine_distance,
  (1.0 - distance) AS cosine_similarity
FROM
  VECTOR_SEARCH(
    TABLE `my-project-id.spark_ml_workshop.multimodal_incident_embeddings`,
    'embedding_768d',
    TABLE query_vec,
    query_column_to_search => 'q_embedding',
    top_k => 5,
    distance_type => 'COSINE'
  )
ORDER BY
  cosine_distance ASC;

-- 3. Synthesize grounded root-cause remediation with BigQuery AI.GENERATE and gemini-3.8-flash
SELECT
  incident_id,
  service_name,
  severity_tier,
  AI.GENERATE(
    ('Synthesize root cause and remediation steps for sanitized telemetry note: ', sanitized_note),
    endpoint => 'gemini-3.8-flash'
  ) AS grounded_remediation_plan
FROM
  `my-project-id.spark_ml_workshop.multimodal_incident_embeddings`
WHERE
  severity_tier = 'CRITICAL'
LIMIT 10;
