-- ============================================================================
-- Sub-Module 02.3: GQL Element Functions & Compliant Subqueries
-- ============================================================================

-- 1. Element Inspection (`LABELS`, `ELEMENT_ID`, `SAME`, `SOURCE_NODE_ID`, `CASE`)
GRAPH `bq_graph_workshop.FinGraph`
MATCH (a1:Account)-[t:Transfers]->(a2:Account)
WHERE NOT SAME(a1, a2)
LET transfer_severity = CASE
  WHEN t.amount >= 100000.0 THEN 'CRITICAL_LARGE_WIRE'
  WHEN t.channel = 'CRYPTO_BRIDGE' THEN 'HIGH_CRYPTO_CHANNEL'
  ELSE 'STANDARD'
END
RETURN
  ELEMENT_ID(a1) AS src_elem_id,
  SOURCE_NODE_ID(t) AS edge_src_id,
  DESTINATION_NODE_ID(t) AS edge_dst_id,
  LABELS(t) AS edge_labels,
  t.amount AS amount,
  transfer_severity
ORDER BY amount DESC;

-- 2. Using `ARRAY` Subquery with Explicit Inner `GRAPH` Declaration
GRAPH `bq_graph_workshop.FinGraph`
MATCH (p:Person {person_id: 'P002'})
LET frozen_accounts_count = ARRAY_LENGTH(
  ARRAY {
    GRAPH `bq_graph_workshop.FinGraph`
    MATCH (a:Account {is_frozen: TRUE})
    RETURN a.account_id
  }
)
RETURN p.full_name, p.risk_tier, frozen_accounts_count;
