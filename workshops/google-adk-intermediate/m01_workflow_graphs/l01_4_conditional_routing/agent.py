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
"""Lesson l01_4: Deterministic conditional routing with Event(route=...) and DEFAULT_ROUTE."""

from __future__ import annotations

import os
import re
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import DEFAULT_ROUTE, Workflow

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
MAX_BYTES_BILLED = 100_000_000
_CLIENTS: dict[str, Any] = {}
_PCT_RE = re.compile(r"(?<!\d)(\d{1,6})[ \t]*%")

_ORDER_STATUS_SQL = (
    "SELECT status, COUNT(*) AS order_count FROM "
    "`bigquery-public-data.thelook_ecommerce.orders` GROUP BY status LIMIT 5"
)


def configure_clients(*, bq_client: Any = None) -> None:
    """Inject or reset optional BigQuery client for deterministic testing."""
    if bq_client is None:
        _CLIENTS.pop("bq", None)
    else:
        _CLIENTS["bq"] = bq_client


def _query_order_sample_count() -> int:
    client = _CLIENTS.get("bq")
    if client is not None:
        rows = client.query(_ORDER_STATUS_SQL, maximum_bytes_billed=MAX_BYTES_BILLED)
        return len(rows)
    from google.cloud import bigquery

    bq = bigquery.Client(project=os.getenv("GOOGLE_CLOUD_PROJECT") or None)
    cfg = bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES_BILLED)
    return len(list(bq.query(_ORDER_STATUS_SQL, job_config=cfg).result()))


def classify_kpi_anomaly(node_input: str, ctx: Context) -> Event:
    """Classify TheLook KPI drop severity and emit an explicit ADK 2.15 route label."""
    text = str(node_input)
    lowered = text.lower()
    pct_match = _PCT_RE.search(text)
    drop_pct = int(pct_match.group(1)) if pct_match and "drop" in lowered else 0
    if "critical" in lowered or drop_pct >= 30:
        severity = "critical"
    elif "warning" in lowered or drop_pct >= 10:
        severity = "warning"
    else:
        severity = "normal"  # Intentionally unmapped -> handled by DEFAULT_ROUTE
    sample_count = _query_order_sample_count()
    return Event(
        output=f"severity={severity};drop_pct={drop_pct};sample_rows={sample_count}",
        route=severity,
        state={
            "anomaly_severity": severity,
            "drop_pct": drop_pct,
            "order_sample_count": sample_count,
            "raw_alert": text,
        },
    )


critical_pager_agent = LlmAgent(
    name="critical_pager_agent",
    model=MODEL_ID,
    instruction=(
        "ROLE:CRIT_PAGER Write an urgent CRITICAL incident escalation for TheLook:\n"
        "Alert: {raw_alert} (severity={anomaly_severity})."
    ),
    output_key="triage_response",
)

warning_digest_agent = LlmAgent(
    name="warning_digest_agent",
    model=MODEL_ID,
    instruction=(
        "ROLE:WARN_DIGEST Write a concise WARNING digest entry for TheLook:\n"
        "Alert: {raw_alert} (severity={anomaly_severity})."
    ),
    output_key="triage_response",
)

steady_state_agent = LlmAgent(
    name="steady_state_agent",
    model=MODEL_ID,
    instruction=(
        "ROLE:STEADY_STATE Confirm steady-state TheLook KPI health for:\n"
        "Alert: {raw_alert} (severity={anomaly_severity})."
    ),
    output_key="triage_response",
)

root_agent = Workflow(
    name="thelook_anomaly_routing_workflow",
    description="Routes TheLook KPI anomalies across critical, warning, and DEFAULT_ROUTE branches.",
    edges=[
        ("START", classify_kpi_anomaly),
        (
            classify_kpi_anomaly,
            {
                "critical": critical_pager_agent,
                "warning": warning_digest_agent,
                DEFAULT_ROUTE: steady_state_agent,
            },
        ),
    ],
)
