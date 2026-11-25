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
"""Lesson l03_1: LLM-driven conversational routing with transfer_to_agent."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
MAX_BYTES_BILLED = 100_000_000
_CLIENTS: dict[str, Any] = {}

_THELOOK_POLICIES: dict[str, str] = {
    "returns": "Unworn items may be returned within 30 days; refunds above $500 require supervisor approval.",
    "sla": "Daily KPI queries must enforce maximum_bytes_billed <= 100 MB and read-only SQL.",
    "pii": "Customer emails, SSNs, phone numbers, and card numbers must be masked via Cloud DLP.",
}


def configure_clients(*, bq_client: Any = None) -> None:
    """Inject or reset optional BigQuery client for deterministic testing."""
    if bq_client is None:
        _CLIENTS.pop("bq", None)
    else:
        _CLIENTS["bq"] = bq_client


def query_thelook_revenue(limit: int = 3) -> dict[str, Any]:
    """Query top completed TheLook product categories by revenue from BigQuery."""
    bounded = max(1, min(int(limit), 10))
    sql = (
        "SELECT p.category, COUNT(DISTINCT oi.order_id) AS orders, ROUND(SUM(oi.sale_price), 2) "
        "AS revenue_usd FROM `bigquery-public-data.thelook_ecommerce.order_items` oi JOIN "
        "`bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
        f"WHERE oi.status = 'Complete' GROUP BY p.category ORDER BY revenue_usd DESC LIMIT {bounded}"
    )
    client = _CLIENTS.get("bq")
    if client is not None:
        rows = [dict(r) for r in client.query(sql, maximum_bytes_billed=MAX_BYTES_BILLED)]
    else:
        from google.cloud import bigquery

        bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES_BILLED)
        rows = [dict(r) for r in bq.query(sql, job_config=cfg).result()]
    return {"limit": bounded, "rows": rows[:bounded]}


def lookup_thelook_policy(topic: str) -> dict[str, str]:
    """Look up canonical TheLook return policy, analytics SLA, or PII handling guidance."""
    lowered = topic.lower()
    for key, text in _THELOOK_POLICIES.items():
        if key in lowered:
            return {"topic": key, "policy": text}
    return {"topic": "returns", "policy": _THELOOK_POLICIES["returns"]}


def _policy_tools() -> list[Any]:
    data_store_id = os.getenv("VERTEX_AI_SEARCH_DATA_STORE_ID", "").strip()
    if data_store_id:
        from google.adk.tools import VertexAiSearchTool

        return [VertexAiSearchTool(data_store_id=data_store_id)]
    return [lookup_thelook_policy]


bigquery_kpi_specialist = LlmAgent(
    name="bigquery_kpi_specialist",
    model=MODEL_ID,
    description="Answers quantitative TheLook revenue, orders, and product category questions using BigQuery.",
    instruction="ROLE:BQ_SPECIALIST Use query_thelook_revenue to answer TheLook KPI questions concisely.",
    tools=[query_thelook_revenue],
)

policy_search_specialist = LlmAgent(
    name="policy_search_specialist",
    model=MODEL_ID,
    description="Answers TheLook return policy, refund approval threshold, SLA, and PII questions.",
    instruction="ROLE:POLICY_SPECIALIST Answer TheLook policy and SLA questions using your policy or search tool.",
    tools=_policy_tools(),
)

root_agent = LlmAgent(
    name="thelook_triage_coordinator",
    model=MODEL_ID,
    description="Routes TheLook analyst requests to the BigQuery or Policy specialist via transfer_to_agent.",
    instruction=(
        "ROLE:TRIAGE_COORD Route revenue/order KPI questions to bigquery_kpi_specialist and "
        "return-policy/SLA/PII questions to policy_search_specialist using transfer_to_agent."
    ),
    sub_agents=[bigquery_kpi_specialist, policy_search_specialist],
)
