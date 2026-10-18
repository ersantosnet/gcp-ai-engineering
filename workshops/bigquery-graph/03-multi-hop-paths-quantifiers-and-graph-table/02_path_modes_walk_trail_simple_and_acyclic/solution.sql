-- ============================================================================
-- Reference Solution (02_path_modes_walk_trail_simple_and_acyclic)
-- ============================================================================
-- ============================================================================
GRAPH `bq_graph_workshop.FinGraph`
MATCH p = TRAIL (a:Account)-[e:Transfers]->{4}(a)
WHERE IS_SIMPLE(p)
RETURN
  a.account_id AS ring_member_account,
  a.bank_name AS bank_name,
  PATH_LENGTH(p) AS ring_size,
  SUM(e.fee_cost) AS total_laundering_fees_usd
ORDER BY ring_member_account;
