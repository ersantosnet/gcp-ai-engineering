-- ============================================================================
-- Exercise 02.3: Using `SAME()` and Conditional Risk Scoring in GQL
-- ============================================================================
-- TASK:
-- Write a GQL query on `bq_graph_workshop.FinGraph` matching `(a1:Account)-[t1:Transfers]->(mid:Account)-[t2:Transfers]->(a2:Account)`
-- where `NOT SAME(a1, a2)` and compute `fee_ratio = (t1.fee_cost + t2.fee_cost) / (t1.amount + t2.amount)`.

-- [STARTER TODO]:
-- GRAPH `bq_graph_workshop.FinGraph`
-- MATCH (a1:Account)-[t1:Transfers]->(mid:Account)-[t2:Transfers]->(a2:Account) ...

-- ============================================================================

-- TODO: Write your SQL / GQL query below (see solution.sql for the reference solution):

SELECT 'TODO: Replace this starter query with your solution' AS exercise_status;
