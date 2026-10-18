-- ============================================================================
-- Reference Solution (02_flattening_hierarchies_with_graph_expand_and_agg)
-- ============================================================================
-- ============================================================================
SELECT
  Department_dept_name AS division_name,
  AGG(Department_total_division_budget_usd) AS division_budget_usd,
  AGG(Team_total_team_cloud_spend_usd) AS team_spend_usd,
  AGG(Department_total_division_budget_usd) - AGG(Team_total_team_cloud_spend_usd) AS remaining_unallocated_budget_usd
FROM GRAPH_EXPAND("bq_graph_workshop.OrgHierarchyGraph")
GROUP BY Department_dept_name;
