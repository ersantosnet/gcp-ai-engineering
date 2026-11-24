# TheLook Canonical E-Commerce KPI Definitions

> **Document ID:** `TLK-POL-003` | **Effective:** 2026-01-01 | **Classification:** `INTERNAL` | **Source Dataset:** `bigquery-public-data.thelook_ecommerce`

## 1. Core Dataset Tables

TheLook analytical reporting relies on four primary tables in `bigquery-public-data.thelook_ecommerce`:

| Table | Granularity | Key Columns for KPI Reporting |
| :--- | :--- | :--- |
| `orders` | One row per customer order | `order_id`, `user_id`, `status`, `created_at`, `num_of_item` |
| `order_items` | One row per purchased line item | `id`, `order_id`, `product_id`, `status`, `sale_price`, `created_at`, `delivered_at`, `returned_at` |
| `products` | Product catalog master | `id`, `category`, `brand`, `department`, `cost`, `retail_price` |
| `users` | Customer profile attributes | `id`, `country`, `traffic_source`, `created_at` (exclude PII columns in queries) |

## 2. Standard KPI Formulas

All analyst agents must apply consistent metric definitions so executive summaries match Finance dashboards:

- **Net Revenue:** Sum of `order_items.sale_price` excluding `Cancelled` and `Returned` line items (for settled reporting, filter `status = 'Complete'`):
  `net_revenue = SUM(CASE WHEN status NOT IN ('Cancelled', 'Returned') THEN sale_price ELSE 0 END)`
- **Gross Merchandise Value (GMV):** Total gross value of all ordered line items (`SUM(order_items.sale_price)`) prior to deducting cancellations or returns.
- **Return Rate (%):** Percentage of shipped/completed items that were returned:
  `return_rate_pct = 100.0 * COUNTIF(status = 'Returned') / NULLIF(COUNTIF(status IN ('Shipped', 'Complete', 'Returned')), 0)`
- **Average Order Value (AOV):** Net or gross revenue divided by distinct qualifying orders:
  `aov = revenue_usd / NULLIF(COUNT(DISTINCT order_id), 0)`
- **Gross Margin (%):** Unit profit margin comparing realized `sale_price` against catalog `products.cost`:
  `gross_margin_pct = 100.0 * SUM(oi.sale_price - p.cost) / NULLIF(SUM(oi.sale_price), 0)`

## 3. Operational Risk Flag Thresholds

| Category Return Rate | `risk_flag` Value | Required Analyst Action |
| :--- | :--- | :--- |
| `< 10.0%` | `HEALTHY` | Standard weekly KPI monitoring |
| `>= 10.0%` | `WATCH_RETURNS` | Highlight sizing/quality drivers and cross-check return policy exclusions |

## 4. Precision and Rounding Standard

- Round monetary KPIs (`revenue_usd`, `aov`, `net_gross_profit`) to **2 decimal places** (`ROUND(..., 2)`) and percentages (`return_rate_pct`, `gross_margin_pct`) to **1–2 decimal places**.
- For multi-step unit-economics or margin projections derived from retrieved metrics, execute deterministic Python arithmetic (for example via `BuiltInCodeExecutor`) rather than estimating mentally.
