-- ============================================================================
-- Reference Solution (04_visual_graph_modeler_and_information_schema_governance)
-- ============================================================================
-- ============================================================================
SELECT
  property_graph_name,
  REGEXP_CONTAINS(UPPER(ddl), r'PROPERTIES\s+(ARE\s+)?ALL\s+COLUMNS') AS uses_unscoped_all_columns,
  REGEXP_CONTAINS(UPPER(ddl), r'MEASURE\s*\(') AS defines_semantic_measures
FROM `bq_graph_workshop.INFORMATION_SCHEMA.PROPERTY_GRAPHS`
ORDER BY property_graph_name;
