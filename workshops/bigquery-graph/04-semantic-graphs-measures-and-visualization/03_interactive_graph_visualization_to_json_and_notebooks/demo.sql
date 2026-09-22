-- ============================================================================
-- Sub-Module 04.3: Network Topology Visualization with `TO_JSON(p)` & `LIMIT 500`
-- ============================================================================

-- Serialize Full Multi-Hop AML Paths as JSON Objects for BigQuery Studio Graph Viewer
GRAPH `bq_graph_workshop.FinGraph`
MATCH p = (owner:Person)-[o:Owns]->(src:Account)-[t:Transfers]->(dst:Account)
RETURN
  TO_JSON(owner) AS owner_node_json,
  TO_JSON(src) AS src_account_json,
  TO_JSON(t) AS transfer_edge_json,
  TO_JSON(dst) AS dst_account_json,
  TO_JSON(p) AS full_path_json
LIMIT 500;
