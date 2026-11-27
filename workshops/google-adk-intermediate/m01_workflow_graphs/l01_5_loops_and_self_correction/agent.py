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
"""Lesson l01_5: Cyclic SQL self-correction loop with a deterministic BigQuery dry-run critic."""

from __future__ import annotations

import os
import re
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import Workflow
from google.genai import types

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
MAX_DRY_RUN_BYTES = 50_000_000
MAX_LOOP_ATTEMPTS = 3
_CLIENTS: dict[str, Any] = {}
_MUTATING_SQL_RE = re.compile(r"\b(?:INSERT|UPDATE|DELETE|DROP|TRUNCATE|MERGE|CREATE|ALTER)\b", re.IGNORECASE)


def configure_clients(*, bq_client: Any = None) -> None:
    """Inject or reset optional BigQuery client for deterministic testing."""
    if bq_client is None:
        _CLIENTS.pop("bq", None)
    else:
        _CLIENTS["bq"] = bq_client


def _strip_sql_fences(raw_sql: str) -> str:
    cleaned = re.sub(r"^```(?:sql)?\s*|```$", "", raw_sql.strip(), flags=re.IGNORECASE)
    return cleaned.strip()


def _estimate_dry_run_bytes(sql: str) -> int:
    client = _CLIENTS.get("bq")
    if client is not None:
        return int(client.dry_run_bytes(sql))
    from google.cloud import bigquery

    bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
    cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
    return int(bq.query(sql, job_config=cfg).total_bytes_processed or 0)


sql_drafter = LlmAgent(
    name="sql_drafter",
    model=MODEL_ID,
    instruction=(
        "ROLE:SQL_DRAFTER Output ONLY raw BigQuery Standard SQL (no markdown fences) computing "
        "top 5 categories by revenue from `bigquery-public-data.thelook_ecommerce.order_items` "
        "AS oi (product_id, sale_price, status) joined to "
        "`bigquery-public-data.thelook_ecommerce.products` AS p (id, category) ON oi.product_id = p.id."
    ),
    output_key="current_sql",
)

sql_refiner = LlmAgent(
    name="sql_refiner",
    model=MODEL_ID,
    instruction=(
        "ROLE:SQL_REFINER Rewrite this SQL to satisfy the dry-run critic feedback. "
        "Output ONLY raw BigQuery Standard SQL.\nCurrent SQL: {current_sql}\nFeedback: {critic_feedback}"
    ),
    output_key="current_sql",
)


def dry_run_critic(node_input: str, ctx: Context) -> Event:
    """Validate read-only SQL and BigQuery dry-run byte cap; route 'revise' or 'approved'."""
    attempts = int(ctx.state.get("loop_attempts", 0)) + 1
    sql = _strip_sql_fences(str(ctx.state.get("current_sql", node_input)))
    is_read_only = sql.upper().startswith(("SELECT", "WITH")) and not _MUTATING_SQL_RE.search(sql)
    est_bytes = _estimate_dry_run_bytes(sql) if is_read_only else MAX_DRY_RUN_BYTES + 1
    passed = is_read_only and est_bytes <= MAX_DRY_RUN_BYTES
    route = "approved" if (passed or attempts >= MAX_LOOP_ATTEMPTS) else "revise"
    feedback = (
        "PASS"
        if passed
        else f"Dry-run {est_bytes:,} B exceeds {MAX_DRY_RUN_BYTES:,} B cap; remove CROSS JOIN and add JOIN + LIMIT."
    )
    return Event(
        output=f"attempt={attempts};route={route};bytes={est_bytes}",
        route=route,
        state={
            "current_sql": sql,
            "loop_attempts": attempts,
            "estimated_bytes": est_bytes,
            "critic_feedback": feedback,
        },
    )


def publish_approved_sql(node_input: str, ctx: Context) -> Event:
    """Emit the approved BigQuery Standard SQL and final dry-run byte summary."""
    sql = str(ctx.state.get("current_sql", node_input))
    attempts = int(ctx.state.get("loop_attempts", 1))
    est_bytes = int(ctx.state.get("estimated_bytes", 0))
    summary = f"SQL approved after {attempts} attempt(s) ({est_bytes:,} B dry-run):\n{sql}"
    return Event(
        content=types.Content(role="model", parts=[types.Part.from_text(text=summary)]),
        output=summary,
        state={"approved_sql": sql},
    )


root_agent = Workflow(
    name="thelook_sql_refinement_loop",
    description="Cyclic BigQuery SQL draft -> dry-run critic -> refiner self-correction workflow.",
    edges=[
        ("START", sql_drafter, dry_run_critic),
        (dry_run_critic, {"revise": sql_refiner, "approved": publish_approved_sql}),
        (sql_refiner, dry_run_critic),
    ],
)
