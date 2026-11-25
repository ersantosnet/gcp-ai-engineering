# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l05_2: Asynchronous BigQuery batch jobs with LongRunningFunctionTool resume."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.apps import App, ResumabilityConfig
from google.adk.tools import LongRunningFunctionTool
from google.adk.tools.tool_context import ToolContext

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
_CLIENTS: dict[str, Any] = {}


def configure_clients(*, bq_client: Any = None) -> None:
    """Inject an optional BigQuery client for demos and unit tests."""
    _CLIENTS["bq_client"] = bq_client


def start_bigquery_kpi_job(sql: str, tool_context: ToolContext) -> dict[str, Any]:
    """Start a non-blocking BigQuery KPI job and return a pending status ticket."""
    bq = _CLIENTS.get("bq_client")
    if bq is not None:
        est_bytes = int(bq.dry_run_bytes(sql))
        job_id = "bqjob-thelook-offline-001"
        tool_context.state["active_bq_job_id"] = job_id
        tool_context.state["active_bq_sql"] = sql
        return {
            "status": "pending",
            "job_id": job_id,
            "estimated_bytes": est_bytes,
        }
    from google.cloud import bigquery

    cfg = bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000)
    client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
    job = client.query(sql, job_config=cfg)
    tool_context.state["active_bq_job_id"] = job.job_id
    tool_context.state["active_bq_sql"] = sql
    return {
        "status": "pending",
        "job_id": job.job_id,
        "location": str(job.location or "US"),
    }


bq_lro_tool = LongRunningFunctionTool(func=start_bigquery_kpi_job)

root_agent = LlmAgent(
    name="thelook_async_bq_agent",
    model=MODEL_ID,
    description="TheLook analyst launching asynchronous BigQuery jobs via LongRunningFunctionTool.",
    instruction=(
        "ROLE:ASYNC_BQ_ANALYST Use start_bigquery_kpi_job to queue BigQuery category aggregations. "
        "When the job is pending, acknowledge the job ID concisely; when results arrive, summarize them."
    ),
    tools=[bq_lro_tool],
)

app = App(
    name="l05_2_long_running_bigquery_jobs",
    root_agent=root_agent,
    resumability_config=ResumabilityConfig(is_resumable=True),
)
