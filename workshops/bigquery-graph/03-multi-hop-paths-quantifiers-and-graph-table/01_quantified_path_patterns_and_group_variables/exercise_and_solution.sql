-- ============================================================================
-- Exercise 03.1: Detecting Multi-Hop Layering Chains Reaching Frozen Accounts
-- ============================================================================
-- TASK:
-- Match 1-to-3 hop `Transfers` paths from any `src:Account` to a frozen `dst:Account {is_frozen: TRUE}`
-- where `NOT SAME(src, dst)` and return `src.account_id`, `dst.account_id`, `ARRAY_LENGTH(e) AS hops`,
-- and `MIN(e.amount) AS bottleneck_transfer_usd`.

-- [STARTER TODO]:
-- GRAPH `bq_graph_workshop.FinGraph`
-- MATCH (src:Account)-[e:Transfers]->{1, 3}(dst:Account {is_frozen: TRUE}) ...

-- ============================================================================
-- SOLUTION:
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
