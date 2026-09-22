-- ============================================================================
-- Exercise 04.4: Building a Unified Multi-Relation Edge List for Visual Analytics
-- ============================================================================
-- TASK:
-- Use `GRAPH_TABLE` over `bq_graph_workshop.FinGraph` to extract a unified `(source_node_id, edge_label, target_node_id)`
-- table across both `:Owns` and `:UsesDevice` edges for visual link analysis.

-- [STARTER TODO]:
-- SELECT * FROM GRAPH_TABLE(`bq_graph_workshop.FinGraph` ...)

-- ============================================================================
-- SOLUTION:
-- ============================================================================
SELECT
  source_node_id,
  edge_label,
  target_node_id
FROM GRAPH_TABLE(
  `bq_graph_workshop.FinGraph`
  MATCH (p:Person)-[e:Owns|UsesDevice]->(target:Account|Device)
  COLUMNS (
    p.person_id AS source_node_id,
    LABELS(e)[OFFSET(0)] AS edge_label,
    ELEMENT_ID(target) AS target_node_id
  )
);
