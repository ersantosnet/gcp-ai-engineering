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
"""Lesson l01_1: Two-stage sequential Workflow extracting TheLook KPIs and narrating a brief."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import Workflow

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
MAX_BYTES_BILLED = 100_000_000
_CLIENTS: dict[str, Any] = {}

_THELOOK_TOP_CATEGORIES_SQL = """
SELECT
  p.category,
  COUNT(DISTINCT oi.order_id) AS orders,
  ROUND(SUM(oi.sale_price), 2) AS revenue_usd
FROM `bigquery-public-data.thelook_ecommerce.order_items` AS oi
JOIN `bigquery-public-data.thelook_ecommerce.products` AS p
  ON oi.product_id = p.id
WHERE oi.status = 'Complete'
GROUP BY p.category
ORDER BY revenue_usd DESC
LIMIT 3
""".strip()


def configure_clients(*, bq_client: Any = None) -> None:
    """Inject or reset optional BigQuery client for deterministic testing."""
    if bq_client is None:
        _CLIENTS.pop("bq", None)
    else:
        _CLIENTS["bq"] = bq_client


def _run_bq_query(sql: str, max_bytes: int = MAX_BYTES_BILLED) -> list[dict[str, Any]]:
    client = _CLIENTS.get("bq")
    if client is not None:
        return [dict(row) for row in client.query(sql, maximum_bytes_billed=max_bytes)]
    from google.cloud import bigquery

    bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
    cfg = bigquery.QueryJobConfig(maximum_bytes_billed=max_bytes)
    return [dict(row) for row in bq.query(sql, job_config=cfg).result()]


def extract_thelook_kpis(node_input: str, ctx: Context) -> Event:
    """Query top completed TheLook categories and store compact KPI rows in session state."""
    rows = _run_bq_query(_THELOOK_TOP_CATEGORIES_SQL)
    lines = [
        f"- {r['category']}: ${float(r['revenue_usd']):,.2f} ({int(r['orders'])} orders)"
        for r in rows
    ]
    summary = "Top TheLook Categories:\n" + "\n".join(lines)
    return Event(
        output=summary,
        state={"top_categories_rows": rows, "kpi_extract": summary, "request_note": node_input},
    )


narrate_kpi_brief = LlmAgent(
    name="narrate_kpi_brief",
    model=MODEL_ID,
    description="Writes a concise executive KPI briefing from extracted TheLook revenue rows.",
    instruction=(
        "ROLE:KPI_NARRATOR Summarize the BigQuery revenue extract below into 3 concise executive "
        "bullets highlighting top categories and revenue:\n{kpi_extract}"
    ),
    output_key="kpi_brief",
)

root_agent = Workflow(
    name="thelook_sequential_kpi_workflow",
    description="Two-stage sequential BigQuery KPI extract and executive narration workflow.",
    edges=[("START", extract_thelook_kpis, narrate_kpi_brief)],
)
