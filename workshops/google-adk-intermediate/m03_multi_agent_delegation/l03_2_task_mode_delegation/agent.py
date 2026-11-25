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
"""Lesson l03_2: Typed task-mode delegation (mode='task', sub_agent.name, finish_task, leaf isolation)."""

from __future__ import annotations

import os
import re
from typing import Any

from google.adk.agents import LlmAgent
from pydantic import BaseModel, Field

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
_CLIENTS: dict[str, Any] = {}
_MUTATING_SQL_RE = re.compile(r"\b(?:INSERT|UPDATE|DELETE|DROP|TRUNCATE|MERGE|CREATE|ALTER)\b", re.I)


class SqlAuditRequest(BaseModel):
    """Typed task input contract exposed on the coordinator's synthesized `sql_audit_worker` tool."""

    sql: str = Field(description="BigQuery Standard SQL query to audit.")
    max_mb: int = Field(default=50, description="Dry-run scan cap in MB.")


class SqlAuditReport(BaseModel):
    """Typed completion payload validated by the worker's synthesized `finish_task` tool."""

    approved: bool = Field(description="True when SQL is read-only and under max_mb.")
    estimated_mb: float = Field(description="BigQuery dry-run scan estimate in MB.")
    issues: list[str] = Field(description="Detected SQL safety or cost violations.")
    recommendation: str = Field(description="Actionable rewrite or approval note.")


def configure_clients(*, bq_client: Any = None) -> None:
    """Inject or reset optional BigQuery client for deterministic testing."""
    if bq_client is None:
        _CLIENTS.pop("bq", None)
    else:
        _CLIENTS["bq"] = bq_client


def check_sql_dry_run(sql: str) -> dict[str, Any]:
    """Check read-only compliance and estimate BigQuery dry-run bytes ($0.00 billed)."""
    cleaned = sql.strip()
    read_only = cleaned.upper().startswith(("SELECT", "WITH")) and not _MUTATING_SQL_RE.search(cleaned)
    client = _CLIENTS.get("bq")
    if client is not None:
        est_bytes = int(client.dry_run_bytes(cleaned))
    else:
        from google.cloud import bigquery

        bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
        cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
        est_bytes = int(bq.query(cleaned, job_config=cfg).total_bytes_processed or 0)
    return {"read_only": read_only, "estimated_mb": round(est_bytes / (1024 * 1024), 1)}


sql_audit_worker = LlmAgent(
    name="sql_audit_worker",
    model=MODEL_ID,
    description="Audits TheLook BigQuery SQL for read-only safety and dry-run scan budget compliance.",
    instruction=(
        "ROLE:SQL_AUDIT_WORKER Call check_sql_dry_run on the provided SQL, then invoke finish_task "
        "with approved, estimated_mb, issues, and recommendation."
    ),
    mode="task",
    input_schema=SqlAuditRequest,
    output_schema=SqlAuditReport,
    tools=[check_sql_dry_run],
    disallow_transfer_to_parent=True,
    disallow_transfer_to_peers=True,
)

root_agent = LlmAgent(
    name="thelook_analytics_manager",
    model=MODEL_ID,
    description="Delegates structured TheLook SQL audits to the sql_audit_worker task agent.",
    instruction=(
        "ROLE:ANALYTICS_MANAGER Delegate SQL audit requests to the sql_audit_worker tool "
        "and present the structured audit report clearly to the analyst."
    ),
    sub_agents=[sql_audit_worker],
)
