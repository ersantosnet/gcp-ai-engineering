-- ============================================================================
-- Exercise 01.2: Authoring a Scoped Property Graph DDL (`CommerceGraph`)
-- ============================================================================
-- TASK:
-- Write a `CREATE OR REPLACE PROPERTY GRAPH` statement for `bq_graph_workshop.CommerceGraph`
-- with safe aliases (`AS Product`, `AS Supplier`, `AS SuppliedBy`) that scopes `Product`
-- properties to `(product_id, product_name, category, spec_summary)` — intentionally
-- excluding `description_embedding` from standard GQL scans!

-- [STARTER TODO]:
-- CREATE OR REPLACE PROPERTY GRAPH `bq_graph_workshop.CommerceGraph` ...

-- ============================================================================
-- SOLUTION:
-- ============================================================================
CREATE OR REPLACE PROPERTY GRAPH `bq_graph_workshop.CommerceGraph`
  NODE TABLES (
    `bq_graph_workshop.products_catalog_graph` AS Product
      KEY (product_id)
      LABEL Product
      PROPERTIES (product_id, product_name, category, spec_summary),
    `bq_graph_workshop.suppliers` AS Supplier
      KEY (supplier_id)
      LABEL Supplier
      PROPERTIES (supplier_id, supplier_name, iso_certified, region)
  )
  EDGE TABLES (
    `bq_graph_workshop.product_supplied_by` AS SuppliedBy
      KEY (supply_link_id)
      SOURCE KEY (product_id) REFERENCES Product (product_id)
      DESTINATION KEY (supplier_id) REFERENCES Supplier (supplier_id)
      LABEL SuppliedBy
      PROPERTIES (supply_link_id, lead_time_days)
  );
