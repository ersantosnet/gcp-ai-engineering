-- ============================================================================
-- Sub-Module 04.2: Flattening `OrgHierarchyGraph` with `GRAPH_EXPAND` & `AGG()`
-- ============================================================================

-- Compare Grain-Locked `AGG(Department_total_division_budget_usd)` ($5M)
-- Against Naive `SUM(Department_allocated_budget_usd)` ($15M 3x Overcounted!)
SELECT
  Department_dept_name AS division_name,
  COUNT(Team_team_id) AS child_teams_joined,
  SUM(Department_allocated_budget_usd) AS naive_overcounted_sql_sum_usd,
  AGG(Department_total_division_budget_usd) AS grain_locked_division_budget_usd,
  AGG(Team_total_team_headcount) AS total_engineering_headcount,
  AGG(Team_total_team_cloud_spend_usd) AS total_team_cloud_spend_usd
FROM GRAPH_EXPAND("bq_graph_workshop.OrgHierarchyGraph")
GROUP BY Department_dept_name;
