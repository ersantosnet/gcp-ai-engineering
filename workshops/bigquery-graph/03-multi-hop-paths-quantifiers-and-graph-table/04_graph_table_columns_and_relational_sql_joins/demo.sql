-- ============================================================================
-- Sub-Module 03.4: `GRAPH_TABLE` with Relational SQL Joins & Window Functions
-- ============================================================================

WITH graph_flows AS (
  SELECT
    owner_id,
    owner_name,
    risk_tier,
    src_account,
    dst_account,
    transfer_usd
  FROM GRAPH_TABLE(
    `bq_graph_workshop.FinGraph`
    MATCH (p:Person)-[:Owns]->(src:Account)-[t:Transfers]->(dst:Account)
    COLUMNS (
      p.person_id AS owner_id,
      p.full_name AS owner_name,
      p.risk_tier AS risk_tier,
      src.account_id AS src_account,
      dst.account_id AS dst_account,
      t.amount AS transfer_usd
    )
  )
)
SELECT
  gf.owner_name,
  gf.risk_tier,
  gf.src_account,
  gf.dst_account,
  gf.transfer_usd,
  acct.balance_usd AS dst_current_balance_usd,
  ROUND(gf.transfer_usd / NULLIF(acct.balance_usd, 0) * 100, 2) AS pct_of_dst_balance,
  RANK() OVER (PARTITION BY gf.risk_tier ORDER BY gf.transfer_usd DESC) AS rank_in_risk_tier
FROM graph_flows AS gf
JOIN `bq_graph_workshop.accounts` AS acct
  ON gf.dst_account = acct.account_id
ORDER BY gf.transfer_usd DESC;
