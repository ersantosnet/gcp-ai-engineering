-- ============================================================================
-- Sub-Module 02.3: Vector Indexes (IVF vs TREE_AH), STORING & Index Governance
-- ============================================================================

-- 1. Create a TREE_AH (ScaNN) Vector Index with STORING() and lexical_search_columns
CREATE OR REPLACE VECTOR INDEX `bbc_articles_tree_ah_idx`
ON `bq_ai_workshop.bbc_article_embeddings`(embedding)
STORING (article_id, category, title, article_excerpt)
OPTIONS (
  index_type = 'TREE_AH',
  distance_type = 'COSINE',
  tree_ah_options = '{"leaf_node_embedding_count": 500, "normalization_type": "L2"}'
);

-- 2. Alternative: Create an IVF Vector Index with custom num_lists
-- CREATE OR REPLACE VECTOR INDEX `bbc_articles_ivf_idx`
-- ON `bq_ai_workshop.bbc_article_embeddings`(embedding)
-- STORING (article_id, category, title)
-- OPTIONS (
--   index_type = 'IVF',
--   distance_type = 'COSINE',
--   ivf_options = '{"num_lists": 100}'
-- );

-- 3. Monitor Vector Index Health & Coverage Percentage via INFORMATION_SCHEMA
SELECT
  table_name,
  index_name,
  index_status,
  coverage_percentage,
  last_refresh_time,
  disable_reason
FROM `bq_ai_workshop.INFORMATION_SCHEMA.VECTOR_INDEXES`;

-- 4. Inspect Indexed & Stored Columns via INFORMATION_SCHEMA.VECTOR_INDEX_COLUMNS
SELECT
  index_name,
  index_column_name,
  index_field_path
FROM `bq_ai_workshop.INFORMATION_SCHEMA.VECTOR_INDEX_COLUMNS`;

-- 5. Inspect Partition/List Distribution Skew via VECTOR_INDEX.STATISTICS TVF
SELECT *
FROM VECTOR_INDEX.STATISTICS(
  TABLE `bq_ai_workshop.bbc_article_embeddings`,
  'bbc_articles_tree_ah_idx'
)
LIMIT 10;
