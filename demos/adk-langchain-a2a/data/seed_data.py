"""Deterministic synthetic E-Commerce & Customer Operations SQLite dataset generator.

Creates and populates `data/ecommerce_ops.sqlite3` with four relational tables:
  1. `customers`        — Customer profiles, loyalty tiers, and lifetime value (LTV)
  2. `products`         — Product catalog, unit price, inventory stock, and defect rates
  3. `orders`           — Customer orders, totals, shipping status, and delay days
  4. `support_tickets`  — Open/resolved tickets linked to orders with SLA breach tracking

Also provides read-only query helpers used by the LangChain SQL Specialist Agent
and the Interactive A2A Inspector Web UI.
"""

from __future__ import annotations

from pathlib import Path
import re
import sqlite3
from typing import Any

DB_PATH = Path(__file__).resolve().parent / "ecommerce_ops.sqlite3"

CUSTOMERS_SEED = [
    ("CUST-1001", "Alice Rivera", "alice.rivera@example.com", "VIP_PLATINUM", 14850.00, "US-WEST", "ACTIVE"),
    ("CUST-1002", "Marcus Vance", "marcus.vance@example.com", "VIP_GOLD", 6420.50, "US-EAST", "ACTIVE"),
    ("CUST-1003", "Priya Patel", "priya.patel@example.com", "VIP_PLATINUM", 19200.00, "EU-CENTRAL", "ACTIVE"),
    ("CUST-1004", "Devon Brooks", "devon.brooks@example.com", "STANDARD", 840.00, "US-CENTRAL", "ACTIVE"),
    ("CUST-1005", "Elena Rostova", "elena.rostova@example.com", "VIP_GOLD", 5310.00, "EU-WEST", "ACTIVE"),
    ("CUST-1006", "Kenji Sato", "kenji.sato@example.com", "VIP_PLATINUM", 22400.00, "APAC-EAST", "ACTIVE"),
    ("CUST-1007", "Hannah Abbott", "hannah.abbott@example.com", "STANDARD", 310.25, "US-WEST", "ACTIVE"),
    ("CUST-1008", "Carlos Mendez", "carlos.mendez@example.com", "VIP_GOLD", 7890.00, "LATAM-NORTH", "ACTIVE"),
]

PRODUCTS_SEED = [
    ("SKU-NVX-900", "Vertex Edge AI Workstation", "Hardware", 2400.00, 14, 0.145, "SUP-APEX-01"),
    ("SKU-QNT-420", "Quantum Mesh Wi-Fi 7 Router", "Networking", 350.00, 82, 0.018, "SUP-NETGEARX-02"),
    ("SKU-OPT-770", "OptiCore 4K OLED Monitor", "Displays", 899.00, 6, 0.112, "SUP-VISION-03"),
    ("SKU-ARC-210", "ArcLight Mechanical Keyboard", "Peripherals", 180.00, 145, 0.009, "SUP-KEYLAB-04"),
    ("SKU-TIT-550", "Titan NVMe 8TB RAID Array", "Storage", 1150.00, 9, 0.089, "SUP-APEX-01"),
    ("SKU-PUL-310", "Pulse ANC Studio Headphones", "Audio", 290.00, 64, 0.021, "SUP-SONIC-05"),
]

ORDERS_SEED = [
    ("ORD-5001", "CUST-1001", "SKU-NVX-900", 1, 2400.00, "DELAYED", 9, "2026-09-10"),
    ("ORD-5002", "CUST-1002", "SKU-OPT-770", 2, 1798.00, "DELIVERED_DEFECTIVE", 2, "2026-09-12"),
    ("ORD-5003", "CUST-1003", "SKU-NVX-900", 2, 4800.00, "DELAYED", 12, "2026-09-08"),
    ("ORD-5004", "CUST-1004", "SKU-ARC-210", 1, 180.00, "DELIVERED", 0, "2026-09-18"),
    ("ORD-5005", "CUST-1005", "SKU-TIT-550", 1, 1150.00, "DELAYED", 7, "2026-09-14"),
    ("ORD-5006", "CUST-1006", "SKU-NVX-900", 1, 2400.00, "DELIVERED_DEFECTIVE", 4, "2026-09-11"),
    ("ORD-5007", "CUST-1007", "SKU-PUL-310", 1, 290.00, "DELIVERED", 0, "2026-09-20"),
    ("ORD-5008", "CUST-1008", "SKU-OPT-770", 1, 899.00, "DELAYED", 6, "2026-09-15"),
    ("ORD-5009", "CUST-1001", "SKU-TIT-550", 1, 1150.00, "DELIVERED", 1, "2026-09-02"),
    ("ORD-5010", "CUST-1003", "SKU-QNT-420", 3, 1050.00, "DELIVERED", 0, "2026-09-05"),
    ("ORD-5011", "CUST-1006", "SKU-OPT-770", 2, 1798.00, "DELAYED", 10, "2026-09-09"),
    ("ORD-5012", "CUST-1002", "SKU-QNT-420", 1, 350.00, "DELIVERED", 0, "2026-09-19"),
]

SUPPORT_TICKETS_SEED = [
    ("TKT-901", "ORD-5001", "CUST-1001", "SHIPPING_SLA_BREACH", "CRITICAL", 1, "OPEN", "Workstation delayed 9 days; VIP Platinum SLA is 3 days max."),
    ("TKT-902", "ORD-5002", "CUST-1002", "HARDWARE_DEFECT_RMA", "HIGH", 0, "OPEN", "Dual OLED monitors arrived with panel flicker; requesting instant replacement or refund."),
    ("TKT-903", "ORD-5003", "CUST-1003", "SHIPPING_SLA_BREACH", "CRITICAL", 1, "OPEN", "Enterprise 2x Workstation order ($4,800) stuck at customs hub for 12 days."),
    ("TKT-904", "ORD-5005", "CUST-1005", "SHIPPING_SLA_BREACH", "HIGH", 1, "OPEN", "Titan NVMe RAID Array delayed 7 days."),
    ("TKT-905", "ORD-5006", "CUST-1006", "HARDWARE_DEFECT_RMA", "CRITICAL", 1, "OPEN", "Thermal throttling on SKU-NVX-900 unit; VIP Platinum customer requesting RMA + SLA credit."),
    ("TKT-906", "ORD-5008", "CUST-1008", "SHIPPING_SLA_BREACH", "MEDIUM", 1, "OPEN", "Monitor shipment delayed 6 days."),
    ("TKT-907", "ORD-5011", "CUST-1006", "SHIPPING_SLA_BREACH", "CRITICAL", 1, "OPEN", "Second order for CUST-1006 delayed 10 days; high churn risk."),
    ("TKT-908", "ORD-5004", "CUST-1004", "GENERAL_INQUIRY", "LOW", 0, "RESOLVED", "Keycap layout question answered."),
]


def ensure_database(db_path: Path | None = None, force_reset: bool = False) -> Path:
  """Ensures `ecommerce_ops.sqlite3` exists and is seeded with deterministic records.

  Args:
      db_path: Optional override path for the SQLite database file.
      force_reset: If True, drops and recreates all tables.

  Returns:
      Path to the initialized SQLite database file.
  """
  target_path = db_path or DB_PATH
  target_path.parent.mkdir(parents=True, exist_ok=True)

  if target_path.exists() and not force_reset:
    # Check if tables already exist and have rows
    try:
      with sqlite3.connect(target_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        if count >= len(ORDERS_SEED):
          return target_path
    except sqlite3.Error:
      pass

  with sqlite3.connect(target_path) as conn:
    cursor = conn.cursor()
    cursor.executescript(
        """
        DROP TABLE IF EXISTS support_tickets;
        DROP TABLE IF EXISTS orders;
        DROP TABLE IF EXISTS products;
        DROP TABLE IF EXISTS customers;

        CREATE TABLE customers (
            customer_id TEXT PRIMARY KEY,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL,
            loyalty_tier TEXT NOT NULL,
            lifetime_value_usd REAL NOT NULL,
            region TEXT NOT NULL,
            account_status TEXT NOT NULL
        );

        CREATE TABLE products (
            sku TEXT PRIMARY KEY,
            product_name TEXT NOT NULL,
            category TEXT NOT NULL,
            unit_price_usd REAL NOT NULL,
            stock_quantity INTEGER NOT NULL,
            defect_rate REAL NOT NULL,
            supplier_id TEXT NOT NULL
        );

        CREATE TABLE orders (
            order_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            sku TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            order_total_usd REAL NOT NULL,
            order_status TEXT NOT NULL,
            days_delayed INTEGER NOT NULL,
            order_date TEXT NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES customers (customer_id),
            FOREIGN KEY (sku) REFERENCES products (sku)
        );

        CREATE TABLE support_tickets (
            ticket_id TEXT PRIMARY KEY,
            order_id TEXT NOT NULL,
            customer_id TEXT NOT NULL,
            issue_type TEXT NOT NULL,
            severity TEXT NOT NULL,
            sla_breached INTEGER NOT NULL,
            ticket_status TEXT NOT NULL,
            summary TEXT NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders (order_id),
            FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
        );
        """
    )
    cursor.executemany(
        "INSERT INTO customers VALUES (?, ?, ?, ?, ?, ?, ?)", CUSTOMERS_SEED
    )
    cursor.executemany(
        "INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?)", PRODUCTS_SEED
    )
    cursor.executemany(
        "INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?)", ORDERS_SEED
    )
    cursor.executemany(
        "INSERT INTO support_tickets VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        SUPPORT_TICKETS_SEED,
    )
    conn.commit()

  return target_path


_READONLY_SQL_PATTERN = re.compile(r"^\s*(SELECT|WITH)\b", re.IGNORECASE)
_FORBIDDEN_SQL_KEYWORDS = re.compile(
    r"\b(DROP|DELETE|UPDATE|INSERT|ALTER|ATTACH|DETACH|PRAGMA|REPLACE|CREATE)\b",
    re.IGNORECASE,
)


def execute_readonly_sql(
    sql_query: str, params: tuple[Any, ...] = (), db_path: Path | None = None
) -> list[dict[str, Any]]:
  """Executes a strictly read-only SQL query against the E-Commerce SQLite dataset.

  Enforces both regex keyword validation and SQLite URI `mode=ro` read-only connection
  so untrusted prompts cannot mutate or drop tables.
  """
  cleaned = sql_query.strip().rstrip(";")
  if not _READONLY_SQL_PATTERN.match(cleaned):
    raise ValueError(
        "Security Guardrail: Only read-only SELECT or WITH queries are permitted."
    )
  if _FORBIDDEN_SQL_KEYWORDS.search(cleaned):
    raise ValueError(
        "Security Guardrail: Mutating or administrative SQL keywords are forbidden."
    )
  if ";" in cleaned:
    raise ValueError(
        "Security Guardrail: Multi-statement SQL queries are forbidden."
    )

  target_path = ensure_database(db_path)
  uri = f"file:{target_path.as_posix()}?mode=ro"
  with sqlite3.connect(uri, uri=True) as conn:
    conn.row_factory = sqlite3.Row
    rows = conn.execute(cleaned, params).fetchall()
    return [dict(row) for row in rows]


def get_dataset_snapshot(db_path: Path | None = None) -> dict[str, Any]:
  """Returns table counts and full rows for the Web UI dataset explorer."""
  target_path = ensure_database(db_path)
  return {
      "database_path": str(target_path.name),
      "customers": execute_readonly_sql(
          "SELECT * FROM customers ORDER BY lifetime_value_usd DESC",
          db_path=target_path,
      ),
      "products": execute_readonly_sql(
          "SELECT * FROM products ORDER BY defect_rate DESC",
          db_path=target_path,
      ),
      "orders": execute_readonly_sql(
          "SELECT * FROM orders ORDER BY days_delayed DESC",
          db_path=target_path,
      ),
      "support_tickets": execute_readonly_sql(
          "SELECT * FROM support_tickets ORDER BY sla_breached DESC, ticket_id ASC",
          db_path=target_path,
      ),
  }


if __name__ == "__main__":
  path = ensure_database(force_reset=True)
  snapshot = get_dataset_snapshot(path)
  print(f"✅ Seeded SQLite database at: {path}")
  print(
      f"   - customers:       {len(snapshot['customers'])} rows\n"
      f"   - products:        {len(snapshot['products'])} rows\n"
      f"   - orders:          {len(snapshot['orders'])} rows\n"
      f"   - support_tickets: {len(snapshot['support_tickets'])} rows"
  )
