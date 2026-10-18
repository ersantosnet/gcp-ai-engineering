-- ============================================================================
-- Reference Solution (04_borderless_lakehouse_property_graphs_over_apache_iceberg)
-- ============================================================================
-- ============================================================================
CREATE OR REPLACE PROPERTY GRAPH `bq_graph_workshop.HybridLakehouseGraph`
  NODE TABLES (
    `bq_graph_workshop.accounts` AS Account
      KEY (account_id)
      LABEL Account
      PROPERTIES (account_id, bank_name, is_frozen, balance_usd)
  )
  EDGE TABLES (
    `bq_graph_workshop.account_transfers` AS Transfers
      KEY (transfer_id)
      SOURCE KEY (src_account_id) REFERENCES Account (account_id)
      DESTINATION KEY (dst_account_id) REFERENCES Account (account_id)
      LABEL Transfers
      PROPERTIES (transfer_id, amount, channel)
  );
