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
"""Lesson l03_3: Hybrid orchestration with Workflow as NodeTool and AgentTool(include_plugins=False)."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool
from google.adk.workflow import Workflow
from pydantic import BaseModel, Field

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
MAX_BYTES_BILLED = 100_000_000
_CLIENTS: dict[str, Any] = {}


class KpiWorkflowInput(BaseModel):
    """Typed input schema automatically exposed on the wrapped NodeTool."""

    category: str = Field(description="TheLook product category to evaluate.")


def configure_clients(*, bq_client: Any = None) -> None:
    """Inject or reset optional BigQuery client for deterministic testing."""
    if bq_client is None:
        _CLIENTS.pop("bq", None)
    else:
        _CLIENTS["bq"] = bq_client


def extract_category_row(node_input: KpiWorkflowInput) -> dict[str, Any]:
    """Extract read-only BigQuery KPI metrics for the requested TheLook category."""
    sql = (
        "SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, ROUND(SUM(oi.sale_price), 2) "
        "AS revenue_usd FROM `bigquery-public-data.thelook_ecommerce.order_items` oi JOIN "
        "`bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
        "WHERE oi.status = 'Complete' AND p.category = @category GROUP BY p.category LIMIT 1"
    )
    client = _CLIENTS.get("bq")
    if client is not None:
        rows = [dict(r) for r in client.query(sql, maximum_bytes_billed=MAX_BYTES_BILLED)]
    else:
        from google.cloud import bigquery

        bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
        cfg = bigquery.QueryJobConfig(
            maximum_bytes_billed=MAX_BYTES_BILLED,
            query_parameters=[
                bigquery.ScalarQueryParameter("category", "STRING", node_input.category)
            ],
        )
        rows = [dict(r) for r in bq.query(sql, job_config=cfg).result()]
    top = next((r for r in rows if r.get("category") == node_input.category), rows[0] if rows else {})
    return {
        "category": node_input.category,
        "orders": int(top.get("orders", 0)),
        "revenue_usd": float(top.get("revenue_usd", 0.0)),
    }


workflow_brief_writer = LlmAgent(
    name="workflow_brief_writer",
    model=MODEL_ID,
    instruction="ROLE:WF_WRITER Summarize the extracted TheLook category metrics in one executive sentence.",
)

kpi_workflow = Workflow(
    name="thelook_kpi_workflow",
    description="Deterministic 2-step BigQuery KPI extract and executive summary workflow.",
    input_schema=KpiWorkflowInput,
    edges=[("START", extract_category_row, workflow_brief_writer)],
)

glossary_agent = LlmAgent(
    name="kpi_glossary_specialist",
    model=MODEL_ID,
    description="Defines TheLook e-commerce KPI formulas such as return rate, AOV, and gross margin.",
    instruction="ROLE:GLOSSARY Define the requested TheLook e-commerce KPI formula concisely.",
)

root_agent = LlmAgent(
    name="thelook_hybrid_orchestrator",
    model=MODEL_ID,
    description="Calls deterministic KPI workflows as NodeTool and delegates glossary lookups via AgentTool.",
    instruction=(
        "ROLE:HYBRID_ORCH Call thelook_kpi_workflow for deterministic KPI extraction and "
        "kpi_glossary_specialist for formula definitions, then combine both in a clear answer."
    ),
    tools=[kpi_workflow, AgentTool(agent=glossary_agent, include_plugins=False)],
)
