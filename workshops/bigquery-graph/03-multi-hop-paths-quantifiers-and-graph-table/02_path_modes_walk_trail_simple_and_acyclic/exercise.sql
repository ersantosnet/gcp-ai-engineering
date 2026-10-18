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

-- TODO: Write your SQL / GQL query below (see solution.sql for the reference solution):

SELECT 'TODO: Replace this starter query with your solution' AS exercise_status;
