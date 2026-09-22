-- ============================================================================
-- Sub-Module 03.2: Path Modes (`TRAIL` vs. `ACYCLIC`) & Circular AML Ring Detection
-- ============================================================================

-- 1. Detect Circular Round-Trip Money Laundering (`src = dst`) Using `MATCH TRAIL`
GRAPH `bq_graph_workshop.FinGraph`
MATCH p = TRAIL (a:Account {account_id: 'A101'})-[e:Transfers]->{2, 4}(a)
WHERE IS_SIMPLE(p)
RETURN
  a.account_id AS round_trip_account,
  PATH_LENGTH(p) AS cycle_hops,
  SUM(e.amount) AS total_cycled_usd,
  ARRAY_LENGTH(NODES(p)) AS nodes_visited_count;

-- 2. Strictly Loop-Free Lineage Traversal Using `MATCH ACYCLIC`
GRAPH `bq_graph_workshop.FinGraph`
MATCH p = ACYCLIC (src:Account {account_id: 'A101'})-[e:Transfers]->{1, 4}(dst:Account)
RETURN
  src.account_id AS start_account,
  dst.account_id AS end_account,
  PATH_LENGTH(p) AS acyclic_hops,
  SUM(e.amount) AS total_amount_usd
ORDER BY acyclic_hops;
