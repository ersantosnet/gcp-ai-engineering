-- ============================================================================
-- Exercise 04.3: Visualizing Shared Device & Account Fraud Subgraphs with `TO_JSON(p)`
-- ============================================================================
-- TASK:
-- Write a GQL visualization query on `bq_graph_workshop.FinGraph` matching
-- `p = (d:Device {is_emulator: TRUE})<-[:UsesDevice]-(person:Person)-[:Owns]->(acct:Account)`
-- returning `TO_JSON(p) AS fraud_subgraph_json` with `LIMIT 500`.

-- [STARTER TODO]:
-- GRAPH `bq_graph_workshop.FinGraph`
-- MATCH p = ...

-- ============================================================================

-- TODO: Write your SQL / GQL query below (see solution.sql for the reference solution):

SELECT 'TODO: Replace this starter query with your solution' AS exercise_status;
