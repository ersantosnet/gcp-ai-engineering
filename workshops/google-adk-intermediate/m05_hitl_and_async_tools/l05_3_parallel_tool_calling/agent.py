# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l05_3: Concurrent async tool execution across BigQuery, GCS, and Cloud Monitoring."""

from __future__ import annotations

import asyncio
import os
from typing import Any

from google.adk.agents import LlmAgent

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
_CLIENTS: dict[str, Any] = {"delay_sec": 0.0}


def configure_clients(
    *,
    bq_client: Any = None,
    gcs_client: Any = None,
    mon_fn: Any = None,
    delay_sec: float = 0.0,
) -> None:
    """Inject optional clients and benchmark delay for demos and unit tests."""
    _CLIENTS["bq_client"] = bq_client
    _CLIENTS["gcs_client"] = gcs_client
    _CLIENTS["mon_fn"] = mon_fn
    _CLIENTS["delay_sec"] = float(delay_sec)


async def _maybe_delay() -> None:
    delay = float(_CLIENTS.get("delay_sec", 0.0))
    if delay > 0:
        await asyncio.sleep(delay)


async def fetch_bq_category_revenue(category: str) -> dict[str, Any]:
    """Query top TheLook category revenue asynchronously via asyncio.to_thread."""
    await _maybe_delay()
    sql = (
        "SELECT p.category, SUM(oi.sale_price) AS revenue_usd "
        "FROM `bigquery-public-data.thelook_ecommerce.order_items` oi "
        "JOIN `bigquery-public-data.thelook_ecommerce.products` p ON oi.product_id = p.id "
        "GROUP BY p.category ORDER BY revenue_usd DESC LIMIT 3"
    )
    bq = _CLIENTS.get("bq_client")
    if bq is not None:
        rows = await asyncio.to_thread(bq.query, sql, maximum_bytes_billed=100_000_000)
        return {"source": "bigquery", "category": category, "rows": rows[:3]}

    def _run_live_bq() -> list[dict[str, Any]]:
        from google.cloud import bigquery

        cfg = bigquery.QueryJobConfig(maximum_bytes_billed=100_000_000)
        client = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
        return [dict(r.items()) for r in client.query(sql, job_config=cfg).result()]

    return {"source": "bigquery", "category": category, "rows": await asyncio.to_thread(_run_live_bq)}


async def fetch_gcs_analytics_sla(
    blob_name: str = "policies/thelook_analytics_sla.md",
) -> dict[str, Any]:
    """Read TheLook analytics SLA policy document from Cloud Storage asynchronously."""
    await _maybe_delay()
    gcs = _CLIENTS.get("gcs_client")
    if gcs is not None:
        text = await asyncio.to_thread(gcs.download_text, gcs.default_bucket, blob_name)
        return {"source": "gcs", "blob_name": blob_name, "policy_excerpt": text[:200]}

    def _run_live_gcs() -> str:
        from google.cloud import storage

        project = os.getenv("GOOGLE_CLOUD_PROJECT", "my-project-id")
        bucket_name = os.getenv("ADK_ARTIFACTS_BUCKET", f"{project}-adk-intermediate")
        return storage.Client(project=project).bucket(bucket_name).blob(blob_name).download_as_text()

    return {"source": "gcs", "blob_name": blob_name, "policy_excerpt": (await asyncio.to_thread(_run_live_gcs))[:200]}


async def fetch_monitoring_bq_latency(
    metric_type: str = "bigquery.googleapis.com/query/execution_times",
) -> dict[str, Any]:
    """Fetch Cloud Monitoring BigQuery latency descriptor asynchronously."""
    await _maybe_delay()
    mon_fn = _CLIENTS.get("mon_fn")
    if mon_fn is not None:
        return dict(await asyncio.to_thread(mon_fn, metric_type))

    def _run_live_monitoring() -> dict[str, Any]:
        import google.auth
        from google.auth.transport.requests import AuthorizedSession

        creds, default_proj = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        project = os.getenv("GOOGLE_CLOUD_PROJECT") or default_proj or "my-project-id"
        url = f"https://monitoring.googleapis.com/v3/projects/{project}/metricDescriptors/{metric_type}"
        resp = AuthorizedSession(creds).get(url, timeout=15)
        return {"source": "cloud_monitoring", "metric_type": metric_type, "http_status": resp.status_code}

    return await asyncio.to_thread(_run_live_monitoring)


root_agent = LlmAgent(
    name="thelook_parallel_brief_agent",
    model=MODEL_ID,
    description="TheLook analyst gathering BigQuery, GCS, and Cloud Monitoring data concurrently.",
    instruction=(
        "ROLE:PARALLEL_BRIEF_ANALYST Invoke fetch_bq_category_revenue, fetch_gcs_analytics_sla, "
        "and fetch_monitoring_bq_latency together in a single turn, then synthesize one concise brief."
    ),
    tools=[fetch_bq_category_revenue, fetch_gcs_analytics_sla, fetch_monitoring_bq_latency],
)
