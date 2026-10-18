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

-- TODO: Write your SQL / GQL query below (see solution.sql for the reference solution):

SELECT 'TODO: Replace this starter query with your solution' AS exercise_status;
