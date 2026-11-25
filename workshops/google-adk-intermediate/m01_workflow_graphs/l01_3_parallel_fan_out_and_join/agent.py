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
"""Lesson l01_3: Static tuple fan-out, JoinNode barrier, and output_schema predecessors."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.workflow import JoinNode, Workflow
from pydantic import BaseModel

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
MAX_BYTES_BILLED = 100_000_000
_CLIENTS: dict[str, Any] = {}

_SLICE_SQL: dict[str, str] = {
    "revenue": (
        "SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, ROUND(SUM(oi.sale_price), 2) "
        "AS revenue_usd FROM `bigquery-public-data.thelook_ecommerce.order_items` oi JOIN "
        "`bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
        "WHERE oi.status = 'Complete' GROUP BY p.category ORDER BY revenue_usd DESC LIMIT 3"
    ),
    "returns": (
        "SELECT status, COUNT(*) AS order_count FROM "
        "`bigquery-public-data.thelook_ecommerce.orders` GROUP BY status LIMIT 5"
    ),
    "channels": (
        "SELECT traffic_source, COUNT(*) AS users FROM "
        "`bigquery-public-data.thelook_ecommerce.users` GROUP BY traffic_source LIMIT 5"
    ),
}


class BranchKpiMetric(BaseModel):
    """Structured KPI contract required for persistent JoinNode rehydration."""

    slice_name: str
    headline_metric: str
    status: str


def configure_clients(*, bq_client: Any = None) -> None:
    """Inject or reset optional BigQuery client for deterministic testing."""
    if bq_client is None:
        _CLIENTS.pop("bq", None)
    else:
        _CLIENTS["bq"] = bq_client


def query_thelook_slice(slice_name: str) -> dict[str, Any]:
    """Query a read-only TheLook BigQuery KPI slice (`revenue`, `returns`, or `channels`)."""
    sql = _SLICE_SQL.get(slice_name, _SLICE_SQL["revenue"])
    client = _CLIENTS.get("bq")
    if client is not None:
        rows = [dict(r) for r in client.query(sql, maximum_bytes_billed=MAX_BYTES_BILLED)]
    else:
        from google.cloud import bigquery

        bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES_BILLED)
        rows = [dict(r) for r in bq.query(sql, job_config=cfg).result()]
    return {"slice_name": slice_name, "rows": rows[:3]}


revenue_branch = LlmAgent(
    name="revenue_branch",
    model=MODEL_ID,
    instruction="ROLE:REV_BRANCH Call query_thelook_slice('revenue') and return BranchKpiMetric JSON.",
    tools=[query_thelook_slice],
    output_schema=BranchKpiMetric,
    output_key="revenue_metric",
)

returns_branch = LlmAgent(
    name="returns_branch",
    model=MODEL_ID,
    instruction="ROLE:RET_BRANCH Call query_thelook_slice('returns') and return BranchKpiMetric JSON.",
    tools=[query_thelook_slice],
    output_schema=BranchKpiMetric,
    output_key="returns_metric",
)

channel_branch = LlmAgent(
    name="channel_branch",
    model=MODEL_ID,
    instruction="ROLE:CHAN_BRANCH Call query_thelook_slice('channels') and return BranchKpiMetric JSON.",
    tools=[query_thelook_slice],
    output_schema=BranchKpiMetric,
    output_key="channel_metric",
)

join_kpi_branches = JoinNode(
    name="join_kpi_branches",
    description="Barrier collecting all 3 structured branch KPI dicts.",
)

synthesize_kpi_report = LlmAgent(
    name="synthesize_kpi_report",
    model=MODEL_ID,
    instruction=(
        "ROLE:KPI_SYNTH Synthesize the 3 joined TheLook KPIs into a 3-line executive report:\n"
        "- Revenue: {revenue_metric}\n- Returns: {returns_metric}\n- Channels: {channel_metric}"
    ),
)

root_agent = Workflow(
    name="thelook_parallel_kpi_workflow",
    description="Parallel 3-branch TheLook KPI fan-out synchronized through JoinNode.",
    max_concurrency=3,
    edges=[
        (
            "START",
            (revenue_branch, returns_branch, channel_branch),
            join_kpi_branches,
            synthesize_kpi_report,
        )
    ],
)
