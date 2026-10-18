-- ============================================================================
-- Reference Solution (04_graph_table_columns_and_relational_sql_joins)
-- ============================================================================
-- ============================================================================
SELECT
  product_id,
  product_name,
  supplier_name,
  region,
  lead_time_days
FROM GRAPH_TABLE(
  `bq_graph_workshop.CommerceGraph`
  MATCH (prod:Product)-[s:SuppliedBy]->(sup:Supplier)
  COLUMNS (
    prod.product_id AS product_id,
    prod.product_name AS product_name,
    sup.supplier_name AS supplier_name,
    sup.region AS region,
    s.lead_time_days AS lead_time_days
  )
)
WHERE lead_time_days <= 14
ORDER BY lead_time_days ASC;
