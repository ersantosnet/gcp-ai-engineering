-- ============================================================================
-- Exercise 03.2: Auditing All Simple Cycles Across FinGraph with `TRAIL` + `IS_SIMPLE`
-- ============================================================================
-- TASK:
-- Find all 4-hop circular round-trip paths `p = TRAIL (a:Account)-[e:Transfers]->{4}(a)`
-- across `FinGraph` where `IS_SIMPLE(p)` is TRUE, returning `a.account_id`, `a.bank_name`,
-- and `SUM(e.fee_cost) AS total_laundering_fees_usd`.

-- [STARTER TODO]:
-- GRAPH `bq_graph_workshop.FinGraph`
-- MATCH p = TRAIL (a:Account)-[e:Transfers]->{4}(a) ...

-- ============================================================================
-- SOLUTION:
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
