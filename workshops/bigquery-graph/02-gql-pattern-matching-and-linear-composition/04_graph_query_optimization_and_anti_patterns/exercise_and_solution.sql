-- ============================================================================
-- Exercise 02.4: Optimizing Low-Cardinality Anchor Traversals
-- ============================================================================
-- TASK:
-- Start from the low-cardinality anchor `(d:Device {device_id: 'D902'})`, traverse
-- `<-[:UsesDevice]-(p:Person)-[:Owns]->(a:Account)-[t:Transfers]->(dst:Account)`,
-- in a single comprehensive `MATCH` statement, and return the suspect name,
-- source account, destination account, and transfer amount.

-- [STARTER TODO]:
-- GRAPH `bq_graph_workshop.FinGraph`
-- MATCH (d:Device {device_id: 'D902'})...

-- ============================================================================
-- SOLUTION:
-- ============================================================================
GRAPH `bq_graph_workshop.FinGraph`
MATCH (d:Device {device_id: 'D902'})<-[:UsesDevice]-(p:Person)-[:Owns]->(a:Account)-[t:Transfers]->(dst:Account)
RETURN
  d.device_id AS seed_device_id,
  p.full_name AS suspect_name,
  a.account_id AS source_account,
  dst.account_id AS destination_account,
  t.amount AS transfer_amount_usd
ORDER BY transfer_amount_usd DESC;
