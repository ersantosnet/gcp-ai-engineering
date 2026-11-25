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
"""Lesson l02_1: Dynamic ctx.run_node fan-out into bounded parallel_worker nodes."""

from __future__ import annotations

import asyncio
import os
from typing import Any

from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import Workflow, node
from google.genai import types

MAX_BYTES_BILLED = 100_000_000
DEFAULT_CATEGORIES = ["Outerwear & Coats", "Jeans", "Sweaters", "Accessories"]
_CLIENTS: dict[str, Any] = {}
_CONCURRENCY: dict[str, int] = {"active": 0, "peak": 0}


def configure_clients(*, bq_client: Any = None) -> None:
    """Inject or reset optional BigQuery client for deterministic testing."""
    if bq_client is None:
        _CLIENTS.pop("bq", None)
    else:
        _CLIENTS["bq"] = bq_client


def reset_concurrency_meter() -> None:
    """Reset the in-process active/peak parallel worker counter."""
    _CONCURRENCY["active"] = 0
    _CONCURRENCY["peak"] = 0


def _query_category_rows(category: str) -> list[dict[str, Any]]:
    sql = (
        "SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, "
        "ROUND(SUM(oi.sale_price), 2) AS revenue_usd "
        "FROM `bigquery-public-data.thelook_ecommerce.order_items` oi "
        "JOIN `bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
        "WHERE oi.status = 'Complete' AND p.category = @category "
        "GROUP BY p.category LIMIT 1"
    )
    client = _CLIENTS.get("bq")
    if client is not None:
        return [dict(r) for r in client.query(sql, maximum_bytes_billed=MAX_BYTES_BILLED)]
    from google.cloud import bigquery

    bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
    cfg = bigquery.QueryJobConfig(
        maximum_bytes_billed=MAX_BYTES_BILLED,
        query_parameters=[bigquery.ScalarQueryParameter("category", "STRING", category)],
    )
    return [dict(r) for r in bq.query(sql, job_config=cfg).result()]


@node(parallel_worker=True, max_parallel_workers=2)
async def analyze_category_worker(node_input: str) -> dict[str, Any]:
    """Process one TheLook category under a strict 2-worker concurrency cap."""
    _CONCURRENCY["active"] += 1
    _CONCURRENCY["peak"] = max(_CONCURRENCY["peak"], _CONCURRENCY["active"])
    await asyncio.sleep(0.02)
    rows = _query_category_rows(node_input)
    _CONCURRENCY["active"] -= 1
    matched = next((r for r in rows if r.get("category") == node_input), rows[0] if rows else {})
    return {
        "category": node_input,
        "rows": len(rows),
        "revenue_usd": float(matched.get("revenue_usd", 0.0)),
    }


@node(rerun_on_resume=True)
async def dispatch_category_fanout(node_input: str, ctx: Context) -> Event:
    """Dynamically fan out a runtime category list via ctx.run_node with bounded workers."""
    categories = list(DEFAULT_CATEGORIES)
    results = await ctx.run_node(analyze_category_worker, node_input=categories)
    peak = int(_CONCURRENCY["peak"])
    lines = [
        f"- {item['category']}: ${float(item['revenue_usd']):,.2f} ({item['rows']} rows)"
        for item in results
    ]
    summary = f"Dynamic fan-out processed {len(results)} categories (peak={peak}):\n" + "\n".join(lines)
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=summary)]),
        output=summary,
        state={"category_results": results, "peak_parallel_workers": peak},
    )


root_agent = Workflow(
    name="thelook_dynamic_worker_workflow",
    description="Dynamic runtime category fan-out via ctx.run_node and bounded parallel workers.",
    edges=[("START", dispatch_category_fanout)],
)
