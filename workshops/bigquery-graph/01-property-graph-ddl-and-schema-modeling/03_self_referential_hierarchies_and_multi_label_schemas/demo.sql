-- ============================================================================
-- Sub-Module 01.3: Self-Referential Table Reuse (`NO PROPERTIES`) & Multi-Label `|`
-- ============================================================================

-- 1. Traverse the `HasTeam` Logical Edge (Reused from `org_teams` with `NO PROPERTIES`)
GRAPH `bq_graph_workshop.OrgHierarchyGraph`
MATCH (d:Department)-[:HasTeam]->(t:Team)
RETURN
  d.dept_id AS dept_id,
  d.dept_name AS division_name,
  t.team_id AS team_id,
  t.team_name AS team_name,
  t.headcount AS headcount
ORDER BY headcount DESC;

-- 2. Query Multi-Label Disjunction (`:Person|Merchant`) in `FinGraph`
GRAPH `bq_graph_workshop.FinGraph`
MATCH (a:Account)-[rel:Owns|PaidMerchant]-(counterparty:Person|Merchant)
RETURN
  a.account_id AS account_id,
  LABELS(counterparty) AS counterparty_labels,
  ELEMENT_ID(counterparty) AS counterparty_element_id
LIMIT 20;
