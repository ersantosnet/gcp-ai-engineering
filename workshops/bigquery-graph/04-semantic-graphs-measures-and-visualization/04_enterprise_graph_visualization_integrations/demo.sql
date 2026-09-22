-- ============================================================================
-- Sub-Module 04.4: Standardized Edge-List + Node-Attribute Projection for Graphistry / NetworkX
-- ============================================================================

SELECT
  src_id,
  src_bank,
  src_frozen,
  dst_id,
  dst_bank,
  dst_frozen,
  transfer_id,
  amount_usd,
  channel
FROM GRAPH_TABLE(
  `bq_graph_workshop.FinGraph`
  MATCH (src:Account)-[t:Transfers]->(dst:Account)
  COLUMNS (
    src.account_id AS src_id,
    src.bank_name AS src_bank,
    src.is_frozen AS src_frozen,
    dst.account_id AS dst_id,
    dst.bank_name AS dst_bank,
    dst.is_frozen AS dst_frozen,
    t.transfer_id AS transfer_id,
    t.amount AS amount_usd,
    t.channel AS channel
  )
)
ORDER BY amount_usd DESC;
