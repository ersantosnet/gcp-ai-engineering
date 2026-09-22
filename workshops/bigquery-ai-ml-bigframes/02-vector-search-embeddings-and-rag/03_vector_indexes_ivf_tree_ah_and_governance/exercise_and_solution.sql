-- ============================================================================
-- Exercise 02.3: Auditing Vector Index Options & Statistics
-- ============================================================================
-- TASK:
-- Query `bq_ai_workshop.INFORMATION_SCHEMA.VECTOR_INDEX_OPTIONS` to inspect the configured
-- `index_type`, `distance_type`, and `tree_ah_options` for `bbc_articles_tree_ah_idx`.

-- TODO: Write your SQL query below:


-- ============================================================================
-- REFERENCE SOLUTION
-- ============================================================================
SELECT
  table_name,
  index_name,
  option_name,
  option_type,
  option_value
FROM `bq_ai_workshop.INFORMATION_SCHEMA.VECTOR_INDEX_OPTIONS`
WHERE index_name = 'bbc_articles_tree_ah_idx'
ORDER BY option_name;
