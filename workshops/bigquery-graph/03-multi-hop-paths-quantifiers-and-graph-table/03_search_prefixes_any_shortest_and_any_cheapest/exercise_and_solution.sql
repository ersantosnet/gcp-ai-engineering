-- ============================================================================
-- Exercise 03.3: Extracting Node & Edge Arrays from Shortest Paths
-- ============================================================================
-- TASK:
-- Use `MATCH p = ANY SHORTEST (src:Account {account_id: 'A101'})-[e:Transfers]->{1, 4}(dst:Account)`
-- where `NOT SAME(src, dst)` and return `dst.account_id`, `PATH_LENGTH(p) AS hops`,
-- and `ARRAY_LENGTH(EDGES(p)) AS edge_array_len`.

-- [STARTER TODO]:
-- GRAPH `bq_graph_workshop.FinGraph`
-- MATCH p = ANY SHORTEST ...

-- ============================================================================
-- SOLUTION:
-- ============================================================================
GRAPH `bq_graph_workshop.FinGraph`
MATCH p = ANY SHORTEST (src:Account {account_id: 'A101'})-[e:Transfers]->{1, 4}(dst:Account)
WHERE NOT SAME(src, dst)
RETURN
  src.account_id AS origin_account,
  dst.account_id AS target_account,
  PATH_LENGTH(p) AS hops,
  ARRAY_LENGTH(NODES(p)) AS node_count_in_path,
  ARRAY_LENGTH(EDGES(p)) AS edge_array_len
ORDER BY hops ASC;
