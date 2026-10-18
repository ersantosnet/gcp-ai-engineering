-- ============================================================================
-- Reference Solution (01_semantic_graph_search_embeddings_and_vector_search)
-- ============================================================================
-- ============================================================================
GRAPH `bq_graph_workshop.CommerceGraph`
MATCH (seed_prod:Product {product_id: 'SKU01'})-[:SuppliedBy]->(s:Supplier)<-[:SuppliedBy]-(sibling_prod:Product)
WHERE NOT SAME(seed_prod, sibling_prod)
RETURN
  seed_prod.product_name AS matched_product,
  s.supplier_name AS shared_supplier,
  sibling_prod.product_id AS sibling_product_id,
  sibling_prod.product_name AS sibling_product_name,
  sibling_prod.spec_summary AS sibling_spec;
