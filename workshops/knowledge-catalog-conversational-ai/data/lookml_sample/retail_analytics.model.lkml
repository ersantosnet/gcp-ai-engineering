connection: "bigquery_kc_ai_workshop"
include: "/retail_orders.view.lkml"

# Keep Explore Data Agents focused at <= 5 curated Explores for high SQL precision.
explore: retail_fct_orders_certified {
  label: "Retail Orders & Realized Margin"
  description: "Governed Looker Explore synced to Knowledge Catalog with bidirectional BigQuery lineage."
}
