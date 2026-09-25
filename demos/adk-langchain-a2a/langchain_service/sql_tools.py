"""LangChain `@tool` functions for querying the E-Commerce & Customer Operations SQLite dataset."""

from __future__ import annotations

import json
from langchain_core.tools import tool

from data.seed_data import execute_readonly_sql


@tool
def query_ecommerce_sql(sql_query: str) -> str:
  """Execute a read-only SELECT SQL query against the ecommerce_ops SQLite database.

  Available tables and columns:
    - customers(customer_id, full_name, email, loyalty_tier, lifetime_value_usd, region, account_status)
    - products(sku, product_name, category, unit_price_usd, stock_quantity, defect_rate, supplier_id)
    - orders(order_id, customer_id, sku, quantity, order_total_usd, order_status, days_delayed, order_date)
    - support_tickets(ticket_id, order_id, customer_id, issue_type, severity, sla_breached, ticket_status, summary)
  """
  try:
    rows = execute_readonly_sql(sql_query)
    return json.dumps(
        {"status": "success", "row_count": len(rows), "rows": rows}, indent=2
    )
  except Exception as exc:
    return json.dumps({"status": "error", "error": str(exc)}, indent=2)


@tool
def get_delayed_vip_orders() -> str:
  """Retrieve all delayed or defective orders belonging to VIP_PLATINUM or VIP_GOLD customers, joined with support tickets."""
  sql = """
  SELECT
      o.order_id,
      c.customer_id,
      c.full_name,
      c.loyalty_tier,
      c.lifetime_value_usd,
      p.sku,
      p.product_name,
      o.order_total_usd,
      o.order_status,
      o.days_delayed,
      t.ticket_id,
      t.issue_type,
      t.severity,
      t.sla_breached,
      t.summary
  FROM orders o
  JOIN customers c ON o.customer_id = c.customer_id
  JOIN products p ON o.sku = p.sku
  LEFT JOIN support_tickets t ON o.order_id = t.order_id
  WHERE c.loyalty_tier IN ('VIP_PLATINUM', 'VIP_GOLD')
    AND o.order_status IN ('DELAYED', 'DELIVERED_DEFECTIVE')
  ORDER BY o.days_delayed DESC, o.order_total_usd DESC
  """
  rows = execute_readonly_sql(sql)
  return json.dumps(
      {
          "tool": "get_delayed_vip_orders",
          "row_count": len(rows),
          "delayed_vip_orders": rows,
      },
      indent=2,
  )


@tool
def detect_high_defect_products(min_defect_rate: float = 0.08) -> str:
  """Identify products whose defect_rate exceeds `min_defect_rate` along with affected order totals and supplier IDs."""
  sql = """
  SELECT
      p.sku,
      p.product_name,
      p.category,
      p.supplier_id,
      p.unit_price_usd,
      p.stock_quantity,
      p.defect_rate,
      COUNT(o.order_id) AS total_orders,
      SUM(o.order_total_usd) AS total_revenue_exposed_usd
  FROM products p
  LEFT JOIN orders o ON p.sku = o.sku
  WHERE p.defect_rate >= ?
  GROUP BY p.sku, p.product_name, p.category, p.supplier_id, p.unit_price_usd, p.stock_quantity, p.defect_rate
  ORDER BY p.defect_rate DESC
  """
  rows = execute_readonly_sql(sql, (float(min_defect_rate),))
  return json.dumps(
      {
          "tool": "detect_high_defect_products",
          "threshold": min_defect_rate,
          "high_defect_products": rows,
      },
      indent=2,
  )
