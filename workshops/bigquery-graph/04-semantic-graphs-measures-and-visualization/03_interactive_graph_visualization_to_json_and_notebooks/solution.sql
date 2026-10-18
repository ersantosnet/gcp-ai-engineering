-- ============================================================================
-- Reference Solution (03_interactive_graph_visualization_to_json_and_notebooks)
-- ============================================================================
-- ============================================================================
GRAPH `bq_graph_workshop.FinGraph`
MATCH p = (d:Device {is_emulator: TRUE})<-[:UsesDevice]-(person:Person)-[:Owns]->(acct:Account)
RETURN
  TO_JSON(d) AS emulator_device_json,
  TO_JSON(person) AS person_node_json,
  TO_JSON(acct) AS account_node_json,
  TO_JSON(p) AS fraud_subgraph_json
LIMIT 500;
