-- ============================================================================
-- Sub-Module 01.1: Standalone ISO GQL vs. SQL/PGQ (GRAPH_TABLE) Execution
-- ============================================================================

-- 1. Standalone ISO GQL Query (Using Native `GRAPH` Clause + `RETURN`)
GRAPH `bq_graph_workshop.FinGraph`
MATCH (p:Person)-[:Owns]->(a:Account)
WHERE p.risk_tier = 'High'
RETURN
  p.person_id AS person_id,
  p.full_name AS owner_name,
  p.country AS country,
  a.account_id AS account_id,
  a.bank_name AS bank_name,
  a.balance_usd AS balance_usd
ORDER BY balance_usd DESC;

-- 2. ISO SQL/PGQ Query (`GRAPH_TABLE` Embedded in Standard SQL for Rollups)
SELECT
  risk_tier,
  COUNT(DISTINCT person_id) AS owner_count,
  ROUND(SUM(balance_usd), 2) AS total_controlled_balance_usd
FROM GRAPH_TABLE(
  `bq_graph_workshop.FinGraph`
  MATCH (p:Person)-[:Owns]->(a:Account)
  COLUMNS (p.person_id AS person_id, p.risk_tier AS risk_tier, a.balance_usd AS balance_usd)
)
GROUP BY risk_tier
ORDER BY total_controlled_balance_usd DESC;
