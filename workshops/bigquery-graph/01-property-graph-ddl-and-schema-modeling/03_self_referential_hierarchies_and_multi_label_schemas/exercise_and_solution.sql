-- ============================================================================
-- Exercise 01.3: Multi-Label Inspection & Structural Hierarchy Traversal
-- ============================================================================
-- TASK:
-- Query `bq_graph_workshop.OrgHierarchyGraph` to compute the total `headcount`
-- and `cloud_spend_usd` across all `Team` nodes connected to `Department` via `:HasTeam`.

-- [STARTER TODO]:
-- GRAPH `bq_graph_workshop.OrgHierarchyGraph`
-- MATCH (d:Department)-[:HasTeam]->(t:Team) ...

-- ============================================================================
-- SOLUTION:
-- ============================================================================
GRAPH `bq_graph_workshop.OrgHierarchyGraph`
MATCH (d:Department)-[:HasTeam]->(t:Team)
RETURN
  d.dept_name AS division_name,
  COUNT(t.team_id) AS team_count,
  SUM(t.headcount) AS total_headcount,
  SUM(t.cloud_spend_usd) AS total_cloud_spend_usd
GROUP BY division_name;
