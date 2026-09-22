-- ============================================================================
-- Sub-Module 05.1: Semantic Vector Similarity Seed Lookup + `GRAPH_TABLE` Expansion
-- ============================================================================

WITH semantic_seed_products AS (
  SELECT
    product_id,
    product_name,
    spec_summary,
    ROUND(ML.DISTANCE(description_embedding, [0.87, 0.14, -0.03, 0.42], 'COSINE'), 4) AS cosine_distance
  FROM `bq_graph_workshop.products_catalog_graph`
  ORDER BY cosine_distance ASC
  LIMIT 2
)
SELECT
  seed.product_id,
  seed.product_name,
  seed.cosine_distance,
  g.supplier_id,
  g.supplier_name,
  g.region,
  g.lead_time_days
FROM semantic_seed_products AS seed
JOIN GRAPH_TABLE(
  `bq_graph_workshop.CommerceGraph`
  MATCH (p:Product)-[sb:SuppliedBy]->(s:Supplier)
  COLUMNS (
    p.product_id AS product_id,
    s.supplier_id AS supplier_id,
    s.supplier_name AS supplier_name,
    s.region AS region,
    sb.lead_time_days AS lead_time_days
  )
) AS g
  ON seed.product_id = g.product_id
ORDER BY seed.cosine_distance ASC;
