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

-- TODO: Write your SQL / GQL query below (see solution.sql for the reference solution):

SELECT 'TODO: Replace this starter query with your solution' AS exercise_status;
