-- ============================================================================
-- Sub-Module 03.3: `ANY SHORTEST` vs. `ANY CHEAPEST` & Path Functions
-- ============================================================================

-- 1. Find the Minimum-Hop Path (`ANY SHORTEST`) from A102 to Every Reachable Account
GRAPH `bq_graph_workshop.FinGraph`
MATCH p = ANY SHORTEST (src:Account {account_id: 'A102'})-[e:Transfers]->{1, 4}(dst:Account)
WHERE NOT SAME(src, dst)
RETURN
  PATH_FIRST(p).account_id AS start_account,
  PATH_LAST(p).account_id AS end_account,
  PATH_LENGTH(p) AS shortest_hops,
  SUM(e.fee_cost) AS total_fee_on_shortest_path,
  SUM(e.amount) AS total_amount_usd
ORDER BY shortest_hops ASC;
