-- ============================================================================
-- Reference Solution (02_create_property_graph_ddl_nodes_edges_and_keys)
-- ============================================================================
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
