-- ============================================================================
-- Exercise 01.4: Automated Schema Compliance Audit on INFORMATION_SCHEMA
-- ============================================================================
-- TASK:
-- Query `bq_graph_workshop.INFORMATION_SCHEMA.PROPERTY_GRAPHS` to check whether
-- any deployed graph uses the anti-pattern `PROPERTIES ALL COLUMNS` in its `ddl`.

-- [STARTER TODO]:
-- SELECT property_graph_name, ... FROM `bq_graph_workshop.INFORMATION_SCHEMA.PROPERTY_GRAPHS`

-- ============================================================================
-- SOLUTION:
-- ============================================================================
SELECT
  property_graph_name,
  REGEXP_CONTAINS(UPPER(ddl), r'PROPERTIES\s+(ARE\s+)?ALL\s+COLUMNS') AS uses_unscoped_all_columns,
  REGEXP_CONTAINS(UPPER(ddl), r'MEASURE\s*\(') AS defines_semantic_measures
FROM `bq_graph_workshop.INFORMATION_SCHEMA.PROPERTY_GRAPHS`
ORDER BY property_graph_name;
