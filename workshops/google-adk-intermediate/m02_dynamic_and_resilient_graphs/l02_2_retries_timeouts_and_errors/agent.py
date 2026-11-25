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
"""Lesson l02_2: Node RetryConfig, timeout, error routing, and ReflectAndRetryToolPlugin."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.apps import App
from google.adk.events import Event
from google.adk.plugins import ReflectAndRetryToolPlugin
from google.adk.workflow import RetryConfig, Workflow, node
from google.genai import types

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
MAX_BYTES_BILLED = 100_000_000
VALID_CATEGORIES = ("Outerwear & Coats", "Jeans", "Sweaters")
_CLIENTS: dict[str, Any] = {}
_RETRY_STATE: dict[str, Any] = {"node_attempts": 0, "tool_attempts": 0, "fail_first_node": True}


def configure_clients(*, bq_client: Any = None) -> None:
    """Inject or reset optional BigQuery client for deterministic testing."""
    if bq_client is None:
        _CLIENTS.pop("bq", None)
    else:
        _CLIENTS["bq"] = bq_client


def reset_retry_state(*, fail_first_node: bool = True) -> None:
    """Reset deterministic transient fault counters before each run."""
    _RETRY_STATE.update({"node_attempts": 0, "tool_attempts": 0, "fail_first_node": fail_first_node})


def fetch_category_kpi(category: str) -> dict[str, Any]:
    """Fetch read-only TheLook category revenue; rejects unknown aliases for tool reflection retry."""
    _RETRY_STATE["tool_attempts"] += 1
    if category not in VALID_CATEGORIES:
        raise ValueError(f"Invalid category alias '{category}'; valid values: {', '.join(VALID_CATEGORIES)}")
    sql = (
        "SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, ROUND(SUM(oi.sale_price), 2) "
        "AS revenue_usd FROM `bigquery-public-data.thelook_ecommerce.order_items` oi JOIN "
        "`bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
        f"WHERE oi.status = 'Complete' AND p.category = '{category}' GROUP BY p.category LIMIT 1"
    )
    client = _CLIENTS.get("bq")
    if client is not None:
        rows = [dict(r) for r in client.query(sql, maximum_bytes_billed=MAX_BYTES_BILLED)]
    else:
        from google.cloud import bigquery

        bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES_BILLED)
        rows = [dict(r) for r in bq.query(sql, job_config=cfg).result()]
    return {"category": category, "rows": rows[:3]}


@node(
    retry_config=RetryConfig(max_attempts=3, initial_delay=0.02, backoff_factor=1.5, jitter=0.0),
    timeout=5.0,
)
async def extract_with_retry(node_input: str, ctx: Context) -> Event:
    """Recover from a transient backend fault via RetryConfig and route corrupt inputs cleanly."""
    _RETRY_STATE["node_attempts"] += 1
    if _RETRY_STATE["fail_first_node"] and _RETRY_STATE["node_attempts"] == 1:
        raise RuntimeError("Transient BigQuery 503 backend error")
    route = "error" if "corrupt" in str(node_input).lower() else "ok"
    return Event(
        output=f"extract_route={route};attempts={_RETRY_STATE['node_attempts']}",
        route=route,
        state={"extract_attempts": int(_RETRY_STATE["node_attempts"])},
    )


resilient_analyst = LlmAgent(
    name="resilient_analyst",
    model=MODEL_ID,
    instruction=(
        "ROLE:RESILIENT_ANALYST Call fetch_category_kpi for the requested TheLook category "
        "(valid values: Outerwear & Coats, Jeans, Sweaters) and report revenue concisely."
    ),
    tools=[fetch_category_kpi],
)


def degrade_to_cached_kpi(node_input: str) -> Event:
    """Serve a degraded static KPI notice whenever upstream validation emits route='error'."""
    msg = "Degraded KPI notice: corrupt input bypassed live query; serving last verified snapshot."
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=msg)]),
        output=msg,
        state={"degraded_fallback": True},
    )


root_agent = Workflow(
    name="thelook_resilient_kpi_workflow",
    description="Multi-layer resilient Workflow with RetryConfig, error route, and tool reflection.",
    edges=[
        ("START", extract_with_retry),
        (extract_with_retry, {"ok": resilient_analyst, "error": degrade_to_cached_kpi}),
    ],
)

app = App(
    name="l02_2_retries_timeouts_and_errors",
    root_agent=root_agent,
    plugins=[ReflectAndRetryToolPlugin(max_retries=2, throw_exception_if_retry_exceeded=False)],
)
