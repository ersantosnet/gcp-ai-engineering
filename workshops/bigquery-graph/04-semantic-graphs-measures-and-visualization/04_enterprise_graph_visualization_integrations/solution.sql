-- ============================================================================
-- Reference Solution (04_enterprise_graph_visualization_integrations)
-- ============================================================================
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
