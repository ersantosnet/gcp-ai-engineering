- dashboard: executive_retail_margin
  title: Executive Retail Margin (Conversational Analytics Enabled)
  layout: newspaper
  # Binds a curated Looker Conversational Analytics Data Agent directly to the dashboard.
  agent: retail_margin_data_agent
  elements:
  - title: Net Realized Margin by Region
    name: Net Realized Margin by Region
    model: retail_analytics
    explore: retail_fct_orders_certified
    type: looker_column
    fields: [retail_fct_orders_certified.region, retail_fct_orders_certified.net_realized_margin]
