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
-- SOLUTION:
-- ============================================================================
GRAPH `bq_graph_workshop.FinGraph`
MATCH p = (d:Device {is_emulator: TRUE})<-[:UsesDevice]-(person:Person)-[:Owns]->(acct:Account)
RETURN
  TO_JSON(d) AS emulator_device_json,
  TO_JSON(person) AS person_node_json,
  TO_JSON(acct) AS account_node_json,
  TO_JSON(p) AS fraud_subgraph_json
LIMIT 500;
