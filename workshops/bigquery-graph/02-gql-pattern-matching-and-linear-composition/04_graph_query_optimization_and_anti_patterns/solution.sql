-- ============================================================================
-- Reference Solution (04_graph_query_optimization_and_anti_patterns)
-- ============================================================================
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
