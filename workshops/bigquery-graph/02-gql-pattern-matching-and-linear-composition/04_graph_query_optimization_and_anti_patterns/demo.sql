-- ============================================================================
-- Sub-Module 02.4: High-Performance Directional `UNION ALL` vs. Undirected Edges
-- ============================================================================

-- Optimized Directional UNION ALL to Find All Counterparties of Frozen Account 'A102'
GRAPH `bq_graph_workshop.FinGraph`
MATCH (a1:Account {account_id: 'A102'})-[t:Transfers]->(a2:Account)
RETURN
  'OUTBOUND' AS direction,
  a1.account_id AS focus_account,
  a2.account_id AS counterparty_account,
  t.transfer_id AS transfer_id,
  t.amount AS amount_usd

UNION ALL

MATCH (a2:Account)-[t:Transfers]->(a1:Account {account_id: 'A102'})
RETURN
  'INBOUND' AS direction,
  a1.account_id AS focus_account,
  a2.account_id AS counterparty_account,
  t.transfer_id AS transfer_id,
  t.amount AS amount_usd;
