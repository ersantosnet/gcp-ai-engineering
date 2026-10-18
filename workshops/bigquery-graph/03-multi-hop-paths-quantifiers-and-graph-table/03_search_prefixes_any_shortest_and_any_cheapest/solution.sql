-- ============================================================================
-- Reference Solution (03_search_prefixes_any_shortest_and_any_cheapest)
-- ============================================================================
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
