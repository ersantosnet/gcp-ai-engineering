-- ============================================================================
-- Reference Solution (02_linear_statement_composition_let_filter_with_and_next)
-- ============================================================================
-- ============================================================================
GRAPH `bq_graph_workshop.FinGraph`
MATCH (src:Account)-[t:Transfers]->(:Account)
RETURN
  src,
  SUM(t.amount) AS total_outbound_usd
GROUP BY src

NEXT

MATCH (src)<-[:Owns]-(p:Person)
FILTER total_outbound_usd > 50000.0
RETURN
  p.full_name AS sender_name,
  src.account_id AS sender_account,
  total_outbound_usd
ORDER BY total_outbound_usd DESC;
