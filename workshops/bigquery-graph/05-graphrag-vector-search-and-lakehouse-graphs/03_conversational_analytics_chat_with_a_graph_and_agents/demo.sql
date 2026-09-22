-- ============================================================================
-- Sub-Module 05.3: Auditing Graph Metadata Readiness for `graph-chat` Data Agents
-- ============================================================================

-- Verify That `OrgHierarchyGraph` Includes `description`, `synonyms`, and `MEASURE` Metadata
SELECT
  property_graph_name,
  REGEXP_EXTRACT_ALL(ddl, r'description\s*=\s*"([^"]+)"') AS configured_descriptions,
  REGEXP_EXTRACT_ALL(ddl, r'MEASURE\([^)]+\)\s+AS\s+([a-zA-Z0-9_]+)') AS configured_measures
FROM `bq_graph_workshop.INFORMATION_SCHEMA.PROPERTY_GRAPHS`
WHERE property_graph_name = 'OrgHierarchyGraph';
