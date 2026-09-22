-- ============================================================================
-- Sub-Module 03.1: Quantified Paths `{1, 3}` & Group Variable Aggregations
-- ============================================================================

-- Trace 1-to-3 Hop Layering Flows Starting from Account 'A101'
GRAPH `bq_graph_workshop.FinGraph`
MATCH p = (src:Account {account_id: 'A101'})-[e:Transfers]->{1, 3}(dst:Account)
LET hop_count = ARRAY_LENGTH(e)
LET cumulative_volume_usd = SUM(e.amount)
LET cumulative_fees_usd = SUM(e.fee_cost)
RETURN
  src.account_id AS origin_account,
  dst.account_id AS reached_account,
  hop_count,
  cumulative_volume_usd,
  cumulative_fees_usd
ORDER BY hop_count ASC, cumulative_volume_usd DESC;
