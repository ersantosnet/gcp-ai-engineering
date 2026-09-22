-- ============================================================================
-- Exercise 05.2: Building an Anti-Money Laundering (AML) GraphRAG Context Dossier
-- ============================================================================
-- TASK:
-- Use `GRAPH_TABLE` over `bq_graph_workshop.FinGraph` to assemble a textual dossier
-- (`STRING_AGG`) of all high-risk `Person` nodes, their owned `Account` IDs, and
-- any `Device` with `is_emulator = TRUE` ready for an `AI.GENERATE` SAR narrative prompt.

-- [STARTER TODO]:
-- SELECT STRING_AGG(...) FROM GRAPH_TABLE(`bq_graph_workshop.FinGraph` ...)

-- ============================================================================
-- SOLUTION:
-- ============================================================================
SELECT
  STRING_AGG(
    CONCAT(
      'Suspect ', full_name, ' (', person_id, ', Country=', country, ') ',
      'controls Account ', account_id, ' (', bank_name, ', Balance=$', CAST(balance_usd AS STRING), ') ',
      'and accessed via Emulator Device ', device_id, ' (IP=', last_seen_ip, ')'
    ),
    '\n'
  ) AS aml_sar_subgraph_context
FROM GRAPH_TABLE(
  `bq_graph_workshop.FinGraph`
  MATCH (p:Person {risk_tier: 'High'})-[:Owns]->(a:Account),
        (p)-[ud:UsesDevice]->(d:Device {is_emulator: TRUE})
  COLUMNS (
    p.person_id AS person_id,
    p.full_name AS full_name,
    p.country AS country,
    a.account_id AS account_id,
    a.bank_name AS bank_name,
    a.balance_usd AS balance_usd,
    d.device_id AS device_id,
    ud.last_seen_ip AS last_seen_ip
  )
);
