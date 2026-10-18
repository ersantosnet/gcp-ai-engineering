-- ============================================================================
-- Exercise 02.1: Detecting Shared Device Fraud Rings Across Distinct Persons
-- ============================================================================
-- TASK:
-- Write a standalone GQL query on `bq_graph_workshop.FinGraph` that finds pairs of
-- distinct persons (`p1.person_id < p2.person_id`) who log in from the exact same
-- `Device` (`(p1:Person)-[:UsesDevice]->(d:Device)<-[:UsesDevice]-(p2:Person)`).

-- [STARTER TODO]:
-- GRAPH `bq_graph_workshop.FinGraph`
-- MATCH (p1:Person)-[:UsesDevice]->(d:Device)<-[:UsesDevice]-(p2:Person) ...

-- ============================================================================

-- TODO: Write your SQL / GQL query below (see solution.sql for the reference solution):

SELECT 'TODO: Replace this starter query with your solution' AS exercise_status;
