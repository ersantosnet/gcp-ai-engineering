-- ============================================================================
-- Exercise 01.1: Standalone ISO GQL vs. GRAPH_TABLE Aggregation
-- ============================================================================
-- TASK:
-- Write a standalone GQL query against `bq_graph_workshop.FinGraph` that matches
-- `(a:Account)-[p:PaidMerchant]->(m:Merchant)` and returns `a.account_id`,
-- `m.merchant_name`, `m.mcc_category`, and `p.amount` ordered by `p.amount` DESC.

-- [STARTER TODO]:
-- GRAPH `bq_graph_workshop.FinGraph`
-- MATCH ...

-- ============================================================================
-- SOLUTION:
-- ============================================================================
GRAPH `bq_graph_workshop.FinGraph`
MATCH (a:Account)-[p:PaidMerchant]->(m:Merchant)
RETURN
  a.account_id AS account_id,
  m.merchant_name AS merchant_name,
  m.mcc_category AS mcc_category,
  p.amount AS payment_amount_usd
ORDER BY payment_amount_usd DESC;
