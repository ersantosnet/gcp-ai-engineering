-- ============================================================================
-- Reference Solution (03_self_referential_hierarchies_and_multi_label_schemas)
-- ============================================================================
-- ============================================================================
GRAPH `bq_graph_workshop.OrgHierarchyGraph`
MATCH (d:Department)-[:HasTeam]->(t:Team)
RETURN
  d.dept_name AS division_name,
  COUNT(t.team_id) AS team_count,
  SUM(t.headcount) AS total_headcount,
  SUM(t.cloud_spend_usd) AS total_cloud_spend_usd
GROUP BY division_name;
