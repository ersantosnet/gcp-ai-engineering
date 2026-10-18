-- ============================================================================
-- Reference Solution (01_graph_overview_iso_standards_and_architecture)
-- ============================================================================
-- ============================================================================
GRAPH `bq_graph_workshop.FinGraph`
MATCH (a:Account)-[p:PaidMerchant]->(m:Merchant)
RETURN
  a.account_id AS account_id,
  m.merchant_name AS merchant_name,
  m.mcc_category AS mcc_category,
  p.amount AS payment_amount_usd
ORDER BY payment_amount_usd DESC;
