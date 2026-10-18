-- ============================================================================
-- Exercise 02.4: Optimizing Low-Cardinality Anchor Traversals
-- ============================================================================
-- TASK:
-- Start from the low-cardinality anchor `(d:Device {device_id: 'D902'})`, traverse
-- `<-[:UsesDevice]-(p:Person)-[:Owns]->(a:Account)-[t:Transfers]->(dst:Account)`,
-- in a single comprehensive `MATCH` statement, and return the suspect name,
-- source account, destination account, and transfer amount.

-- [STARTER TODO]:
-- GRAPH `bq_graph_workshop.FinGraph`
-- MATCH (d:Device {device_id: 'D902'})...

-- ============================================================================

-- TODO: Write your SQL / GQL query below (see solution.sql for the reference solution):

SELECT 'TODO: Replace this starter query with your solution' AS exercise_status;
