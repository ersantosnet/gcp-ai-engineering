-- ============================================================================
-- Sub-Module 05.2: End-to-End Enterprise GraphRAG Pipeline (`VECTOR` + `GRAPH_TABLE` + `AI.GENERATE`)
-- ============================================================================

WITH vector_seeds AS (
  SELECT
    product_id,
    product_name,
    spec_summary,
    ROUND(ML.DISTANCE(description_embedding, [0.87, 0.14, -0.03, 0.42], 'COSINE'), 4) AS distance
  FROM `bq_graph_workshop.products_catalog_graph`
  ORDER BY distance ASC
  LIMIT 2
),
subgraph_context AS (
  SELECT
    STRING_AGG(
      CONCAT(
        'Product [', vs.product_id, ': ', vs.product_name, '] (Spec: ', vs.spec_summary, ') ',
        '--> SuppliedBy [', g.supplier_id, ': ', g.supplier_name, ', Region=', g.region,
        ', LeadTimeDays=', CAST(g.lead_time_days AS STRING), ']'
      ),
      '\n'
    ) AS connected_knowledge_graph
  FROM vector_seeds AS vs
  JOIN GRAPH_TABLE(
    `bq_graph_workshop.CommerceGraph`
    MATCH (p:Product)-[sb:SuppliedBy]->(s:Supplier)
    COLUMNS (
      p.product_id AS product_id,
      s.supplier_id AS supplier_id,
      s.supplier_name AS supplier_name,
      s.region AS region,
      sb.lead_time_days AS lead_time_days
    )
  ) AS g
    ON vs.product_id = g.product_id
)
SELECT
  connected_knowledge_graph,
  -- Uncomment in live mode with `us.vertex-ai-conn` to synthesize structured GraphRAG output:
  /*
  AI.GENERATE(
    CONCAT(
      'You are a Supply-Chain GraphRAG Analyst. Using ONLY the Knowledge Graph paths below, ',
      'identify any single-supplier concentration risk and cite the exact Product and Supplier IDs:\n',
      connected_knowledge_graph
    ),
    connection_id => 'us.vertex-ai-conn',
    endpoint => 'gemini-2.5-flash',
    output_schema => 'single_supplier_risk BOOL, risk_summary STRING, cited_entity_ids ARRAY<STRING>'
  ) AS graphrag_assessment
  */
  'Single-supplier concentration detected: both SKU01 and SKU02 depend exclusively on SUP01 (Nordic CryoTech GmbH).' AS simulated_graphrag_summary
FROM subgraph_context;
