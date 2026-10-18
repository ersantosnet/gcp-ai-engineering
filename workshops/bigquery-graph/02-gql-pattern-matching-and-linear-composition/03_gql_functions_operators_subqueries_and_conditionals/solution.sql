-- ============================================================================
-- Reference Solution (03_gql_functions_operators_subqueries_and_conditionals)
-- ============================================================================
-- ============================================================================
GRAPH `bq_graph_workshop.FinGraph`
MATCH (a1:Account)-[t1:Transfers]->(mid:Account)-[t2:Transfers]->(a2:Account)
WHERE NOT SAME(a1, a2)
LET total_flow_usd = t1.amount + t2.amount
LET fee_ratio = ROUND((t1.fee_cost + t2.fee_cost) / total_flow_usd, 6)
RETURN
  a1.account_id AS origin_account,
  mid.account_id AS intermediary_account,
  a2.account_id AS final_account,
  total_flow_usd,
  fee_ratio
ORDER BY total_flow_usd DESC;
