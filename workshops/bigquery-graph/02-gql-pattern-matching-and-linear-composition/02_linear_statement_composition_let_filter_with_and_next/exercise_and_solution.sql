-- ============================================================================
-- Exercise 02.2: Two-Stage AML Velocity Pipeline Using NEXT
-- ============================================================================
-- TASK:
-- In Stage 1, match `(src:Account)-[t:Transfers]->(:Account)` and `RETURN src, SUM(t.amount) AS total_outbound_usd GROUP BY src`.
-- Pipe via `NEXT` into Stage 2 to match `(src)<-[:Owns]-(p:Person)`, `FILTER total_outbound_usd > 50000`,
-- and `RETURN p.full_name, src.account_id, total_outbound_usd`.

-- [STARTER TODO]:
-- GRAPH `bq_graph_workshop.FinGraph`
-- MATCH (src:Account)-[t:Transfers]->(:Account) ...

-- ============================================================================
-- SOLUTION:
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
