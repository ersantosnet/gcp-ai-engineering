-- ============================================================================
-- Reference Solution (03_vector_indexes_ivf_tree_ah_and_governance)
-- ============================================================================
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
