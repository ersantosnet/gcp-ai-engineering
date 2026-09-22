-- ============================================================================
-- Sub-Module 02.2: Linear Composition with LET, FILTER, and NEXT Chaining
-- ============================================================================

-- Multi-Linear Pipeline: Aggregate Inbound Transfers in Stage 1 -> Enrich Owners in Stage 2
GRAPH `bq_graph_workshop.FinGraph`
MATCH (:Account)-[t:Transfers]->(dst:Account)
LET net_transfer_usd = t.amount - t.fee_cost
RETURN
  dst,
  COUNT(*) AS inbound_tx_count,
  SUM(net_transfer_usd) AS total_inbound_net_usd
GROUP BY dst

NEXT

MATCH (dst)<-[:Owns]-(owner:Person)
FILTER total_inbound_net_usd >= 100000.0
RETURN
  owner.full_name AS beneficial_owner,
  owner.risk_tier AS risk_tier,
  dst.account_id AS destination_account,
  dst.bank_name AS bank_name,
  inbound_tx_count,
  ROUND(total_inbound_net_usd, 2) AS total_inbound_net_usd
ORDER BY total_inbound_net_usd DESC;
