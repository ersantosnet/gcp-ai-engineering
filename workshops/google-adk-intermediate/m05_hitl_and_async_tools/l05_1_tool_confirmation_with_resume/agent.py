# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l05_1: Dynamic and static HITL tool confirmation with two-turn resume."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.apps import App, ResumabilityConfig
from google.adk.tools import FunctionTool

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
BYTE_CONFIRM_THRESHOLD = 50_000_000
_CLIENTS: dict[str, Any] = {}
EXECUTION_LOG: list[str] = []


def configure_clients(*, bq_client: Any = None) -> None:
    """Inject an optional BigQuery client for demos and unit tests."""
    _CLIENTS["bq_client"] = bq_client


def estimate_query_bytes(sql: str) -> int:
    """Estimate bytes scanned via BigQuery dry run (0 bytes billed)."""
    bq = _CLIENTS.get("bq_client")
    if bq is not None:
        return int(bq.dry_run_bytes(sql))
    from google.cloud import bigquery

    cfg = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
    client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
    return int(client.query(sql, job_config=cfg).total_bytes_processed or 0)


def exceeds_byte_threshold(sql: str) -> bool:
    """Dynamic `require_confirmation` predicate firing when scan exceeds 50 MB."""
    return estimate_query_bytes(sql) > BYTE_CONFIRM_THRESHOLD


def run_cost_guarded_query(sql: str) -> dict[str, Any]:
    """Execute a TheLook BigQuery query after passing the dry-run confirmation gate."""
    est_bytes = estimate_query_bytes(sql)
    EXECUTION_LOG.append(f"query:{est_bytes}")
    bq = _CLIENTS.get("bq_client")
    if bq is not None:
        rows = bq.query(sql, maximum_bytes_billed=500_000_000)
    else:
        from google.cloud import bigquery

        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=500_000_000)
        client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
        rows = [dict(r.items()) for r in client.query(sql, job_config=cfg).result()]
    return {"status": "EXECUTED", "estimated_bytes": est_bytes, "rows": rows[:3]}


def publish_kpi_snapshot(report_title: str) -> dict[str, Any]:
    """Publish a daily TheLook KPI snapshot (always requires human approval)."""
    EXECUTION_LOG.append(f"publish:{report_title}")
    return {"status": "PUBLISHED", "report_title": report_title}


query_tool = FunctionTool(
    func=run_cost_guarded_query,
    require_confirmation=exceeds_byte_threshold,
)
publish_tool = FunctionTool(
    func=publish_kpi_snapshot,
    require_confirmation=True,
)

root_agent = LlmAgent(
    name="thelook_hitl_analyst",
    model=MODEL_ID,
    description="TheLook analyst gating expensive queries and report publishes on human approval.",
    instruction=(
        "ROLE:HITL_ANALYST Use run_cost_guarded_query to answer BigQuery requests and "
        "publish_kpi_snapshot when asked to publish a report. Respect operator confirmations."
    ),
    tools=[query_tool, publish_tool],
)

app = App(
    name="l05_1_tool_confirmation_with_resume",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
