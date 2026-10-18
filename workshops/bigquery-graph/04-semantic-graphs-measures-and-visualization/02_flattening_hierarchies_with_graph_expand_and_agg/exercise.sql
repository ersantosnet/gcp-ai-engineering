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

-- TODO: Write your SQL / GQL query below (see solution.sql for the reference solution):

SELECT 'TODO: Replace this starter query with your solution' AS exercise_status;
