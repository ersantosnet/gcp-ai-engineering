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
"""Hierarchical multi-agent composition wrapping a BigQuery TheLook specialist in AgentTool."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool
from google.cloud import bigquery
from pydantic import BaseModel, Field

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
THELOOK_DATASET = "bigquery-public-data.thelook_ecommerce"


class CategoryBreakdownRequest(BaseModel):
    """Structured request exposed by AgentTool to the coordinator model."""

    category: str = Field(..., min_length=2, description="TheLook product category to inspect.")


def fetch_category_metrics(category: str) -> dict[str, Any]:
    """Query completed order count and revenue for one TheLook product category."""
    sql = f"""
        SELECT
            p.category,
            COUNT(DISTINCT oi.order_id) AS orders,
            ROUND(SUM(oi.sale_price), 2) AS revenue_usd
        FROM `{THELOOK_DATASET}.order_items` AS oi
        JOIN `{THELOOK_DATASET}.products` AS p ON oi.product_id = p.id
        WHERE oi.status = 'Complete' AND LOWER(p.category) = LOWER(@category)
        GROUP BY p.category
    """
    cfg = bigquery.QueryJobConfig(
        maximum_bytes_billed=50 * 1024 * 1024,
        query_parameters=[bigquery.ScalarQueryParameter("category", "STRING", category)],
    )
    client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None, location="US")
    rows = [dict(r) for r in client.query(sql, job_config=cfg).result()]
    return {"category": category, "rows": rows}


sql_specialist = LlmAgent(
    name="thelook_sql_specialist",
    model=os.getenv("GEMINI_LITE_MODEL", "gemini-3.5-flash-lite"),
    description="Queries BigQuery TheLook metrics for a single product category.",
    instruction=(
        "ROLE:SQL_SPECIALIST. Call `fetch_category_metrics` for the requested category "
        "and return a concise factual metric summary."
    ),
    input_schema=CategoryBreakdownRequest,
    tools=[fetch_category_metrics],
)

root_agent = LlmAgent(
    name="thelook_executive_coordinator",
    model=DEFAULT_MODEL,
    description="Executive coordinator that delegates BigQuery lookups to thelook_sql_specialist.",
    instruction=(
        "ROLE:COORDINATOR. When the user asks about a TheLook product category, invoke "
        "`thelook_sql_specialist` via AgentTool and synthesize an executive recommendation."
    ),
    tools=[AgentTool(agent=sql_specialist, include_plugins=False)],
)
