# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Typed Python function tools querying bigquery-public-data.thelook_ecommerce."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.cloud import bigquery

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
THELOOK_DATASET = "bigquery-public-data.thelook_ecommerce"
ALLOWED_TABLES = frozenset({"orders", "order_items", "products", "users"})
MIN_BYTES_BILLED = 10_485_760  # 10 MiB BigQuery on-demand minimum
DEFAULT_MAX_BYTES_BILLED = 50 * 1024 * 1024


def query_thelook_category_revenue(
    limit: int = 5,
    max_bytes_billed: int = DEFAULT_MAX_BYTES_BILLED,
) -> dict[str, Any]:
    """Query top TheLook product categories by completed revenue with a byte cap.

    Args:
        limit: Maximum number of top categories to return (1 to 20).
        max_bytes_billed: Hard BigQuery billing cap in bytes (minimum 10,485,760).
    """
    if not 1 <= limit <= 20:
        return {"status": "error", "error": "limit must be between 1 and 20."}
    if max_bytes_billed < MIN_BYTES_BILLED:
        return {"status": "error", "error": f"max_bytes_billed must be >= {MIN_BYTES_BILLED}."}

    sql = f"""
        SELECT
            p.category,
            COUNT(DISTINCT oi.order_id) AS orders,
            ROUND(SUM(oi.sale_price), 2) AS revenue_usd
        FROM `{THELOOK_DATASET}.order_items` AS oi
        JOIN `{THELOOK_DATASET}.products` AS p ON oi.product_id = p.id
        WHERE oi.status = 'Complete'
        GROUP BY p.category
        ORDER BY revenue_usd DESC
        LIMIT @row_limit
    """
    job_config = bigquery.QueryJobConfig(
        maximum_bytes_billed=max_bytes_billed,
        query_parameters=[bigquery.ScalarQueryParameter("row_limit", "INT64", limit)],
    )
    client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None, location="US")
    rows = [dict(row) for row in client.query(sql, job_config=job_config).result()]
    return {"status": "ok", "dataset": THELOOK_DATASET, "rows": rows}


def get_thelook_table_schema(table_name: str = "orders") -> dict[str, Any]:
    """Inspect column names and types for an allowlisted TheLook public table."""
    cleaned = table_name.strip().lower()
    if cleaned not in ALLOWED_TABLES:
        return {
            "status": "error",
            "error": f"Table '{table_name}' is not allowlisted.",
            "allowed": sorted(ALLOWED_TABLES),
        }
    client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None, location="US")
    table = client.get_table(f"{THELOOK_DATASET}.{cleaned}")
    return {
        "status": "ok",
        "table": f"{THELOOK_DATASET}.{cleaned}",
        "columns": [{"name": f.name, "type": f.field_type} for f in table.schema],
    }


root_agent = LlmAgent(
    name="thelook_bigquery_function_agent",
    model=DEFAULT_MODEL,
    description="TheLook analyst equipped with typed, byte-capped BigQuery Python function tools.",
    instruction=(
        "You are the TheLook e-commerce analyst. Use `query_thelook_category_revenue` "
        "and `get_thelook_table_schema` to answer revenue and schema questions over "
        "bigquery-public-data.thelook_ecommerce. Report tool errors transparently."
    ),
    tools=[query_thelook_category_revenue, get_thelook_table_schema],
)
