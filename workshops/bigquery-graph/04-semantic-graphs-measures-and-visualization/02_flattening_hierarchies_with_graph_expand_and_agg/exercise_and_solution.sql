-- ============================================================================
-- Exercise 04.2: Computing Remaining Unallocated Budget via `GRAPH_EXPAND` + `AGG()`
-- ============================================================================
-- TASK:
-- Query `FROM GRAPH_EXPAND("bq_graph_workshop.OrgHierarchyGraph")` grouped by
-- `Department_dept_name` and compute `unallocated_budget_usd` as
-- `AGG(Department_total_division_budget_usd) - AGG(Team_total_team_cloud_spend_usd)`.

-- [STARTER TODO]:
-- SELECT Department_dept_name, ... FROM GRAPH_EXPAND("bq_graph_workshop.OrgHierarchyGraph")

-- ============================================================================
-- SOLUTION:
-- ============================================================================
SELECT
  Department_dept_name AS division_name,
  AGG(Department_total_division_budget_usd) AS division_budget_usd,
  AGG(Team_total_team_cloud_spend_usd) AS team_spend_usd,
  AGG(Department_total_division_budget_usd) - AGG(Team_total_team_cloud_spend_usd) AS remaining_unallocated_budget_usd
FROM GRAPH_EXPAND("bq_graph_workshop.OrgHierarchyGraph")
GROUP BY Department_dept_name;
