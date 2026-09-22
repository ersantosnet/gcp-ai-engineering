-- ============================================================================
-- Sub-Module 01.4: Catalog Governance via INFORMATION_SCHEMA.PROPERTY_GRAPHS
-- ============================================================================

-- 1. Audit All Deployed Property Graphs & Their Canonical DDLs in `bq_graph_workshop`
SELECT
  property_graph_catalog AS project_id,
  property_graph_schema AS dataset_id,
  property_graph_name,
  LENGTH(ddl) AS ddl_char_length,
  ddl
FROM `bq_graph_workshop.INFORMATION_SCHEMA.PROPERTY_GRAPHS`
ORDER BY property_graph_name;
