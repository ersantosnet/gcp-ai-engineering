# Sample LookML view demonstrating AI-ready semantic curation for Looker Conversational Analytics.
view: retail_fct_orders_certified {
  sql_table_name: `kc_ai_workshop.retail_fct_orders_certified` ;;
  label: "Certified Retail Orders"
  description: "GOLD certified order fact table synced to Knowledge Catalog (~4h Looker Core auto-sync cadence)."

  dimension: order_id {
    primary_key: yes
    type: number
    sql: ${TABLE}.order_id ;;
    description: "Unique retail order identifier."
  }

  dimension: internal_user_surrogate {
    type: number
    hidden: yes
    sql: ${TABLE}.user_id ;;
    description: "Hidden from Conversational Analytics Explore suggestions."
  }

  dimension: region {
    type: string
    sql: ${TABLE}.region ;;
    label: "Sales Region"
    synonyms: ["geo", "market", "territory"]
  }

  dimension: category {
    type: string
    sql: ${TABLE}.category ;;
    label: "Product Category"
    synonyms: ["department", "product line"]
  }

  dimension: status {
    type: string
    sql: ${TABLE}.status ;;
    allowed_value: { label: "Complete" value: "Complete" }
    allowed_value: { label: "Processing" value: "Processing" }
    allowed_value: { label: "Cancelled" value: "Cancelled" }
    allowed_value: { label: "Returned" value: "Returned" }
  }

  measure: net_realized_margin {
    type: sum
    sql: ${TABLE}.gross_margin_usd ;;
    filters: [status: "-Cancelled, -Returned"]
    value_format_name: usd
    label: "Net Realized Margin"
    synonyms: ["realized margin", "net profit dollars"]
    description: "Total gross margin excluding Cancelled and Returned orders."
  }

  measure: active_order_revenue {
    type: sum
    sql: ${TABLE}.net_amount ;;
    filters: [status: "-Cancelled, -Returned"]
    value_format_name: usd
    label: "Active Order Revenue"
    synonyms: ["net sales", "realized revenue"]
  }
}
