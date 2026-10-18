-- ============================================================================
-- Reference Solution (01_quantified_path_patterns_and_group_variables)
-- ============================================================================
-- ============================================================================
GRAPH `bq_graph_workshop.FinGraph`
MATCH (src:Account)-[e:Transfers]->{1, 3}(dst:Account {is_frozen: TRUE})
WHERE NOT SAME(src, dst)
RETURN
  src.account_id AS origin_account,
  dst.account_id AS frozen_target_account,
  ARRAY_LENGTH(e) AS hops,
  MIN(e.amount) AS bottleneck_transfer_usd,
  SUM(e.amount) AS total_path_amount_usd
ORDER BY hops ASC;
