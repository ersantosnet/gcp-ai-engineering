-- ============================================================================
-- Exercise 05.1: Co-Supplied Product Discovery (2-Hop Graph Expansion from Vector Seed)
-- ============================================================================
-- TASK:
-- Starting from the top semantic match (`product_id = 'SKU01'`), traverse 2 hops in
-- `CommerceGraph`: `(seed_prod:Product {product_id: 'SKU01'})-[:SuppliedBy]->(s:Supplier)<-[:SuppliedBy]-(sibling_prod:Product)`
-- where `NOT SAME(seed_prod, sibling_prod)` to find alternative products from the same supplier.

-- [STARTER TODO]:
-- GRAPH `bq_graph_workshop.CommerceGraph`
-- MATCH (seed_prod:Product {product_id: 'SKU01'})...

-- ============================================================================
-- SOLUTION:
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
