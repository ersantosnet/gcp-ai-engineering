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

-- TODO: Write your SQL / GQL query below (see solution.sql for the reference solution):

SELECT 'TODO: Replace this starter query with your solution' AS exercise_status;
