-- ============================================================================
-- Sub-Module 04.1: Semantic Graph DDL with Grain-Locked `MEASURE` & `OPTIONS`
-- ============================================================================

-- Inspect the Semantic Graph DDL of `OrgHierarchyGraph`
SELECT
  property_graph_name,
  ddl
FROM `bq_graph_workshop.INFORMATION_SCHEMA.PROPERTY_GRAPHS`
WHERE property_graph_name = 'OrgHierarchyGraph';
