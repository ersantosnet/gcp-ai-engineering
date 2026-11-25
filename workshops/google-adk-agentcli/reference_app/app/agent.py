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
"""Stage 4 production TheLook Analyst agent for workshops/google-adk-agentcli/."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.plugins.bigquery_agent_analytics_plugin import (
    BigQueryAgentAnalyticsPlugin,
    BigQueryLoggerConfig,
)
from google.adk.skills import load_skill_from_dir
from google.adk.tools.skill_toolset import SkillToolset

from .app_utils.telemetry import ensure_safe_telemetry_defaults

ensure_safe_telemetry_defaults()

MAX_BYTES_BILLED = 50_000_000
THELOOK_DATASET = "bigquery-public-data.thelook_ecommerce"
SKILL_DIR = Path(__file__).resolve().parent / "skills" / "thelook-kpi-analyst"
_PLACEHOLDER_PROJECTS = frozenset(
    {
        "",
        "your-gcp-project-id",
        "your-project-id",
        "your-project",
        "my-project-id",
        "my-project",
        "example-project",
        "project-id",
    }
)

_bq_client_override: Any = None


def set_bigquery_client(client: Any | None) -> None:
    """Inject or clear a BigQuery client override (used by offline tests and demos)."""
    global _bq_client_override
    _bq_client_override = client


def query_thelook_revenue_by_category(limit: int = 5) -> dict[str, Any]:
    """Query top TheLook e-commerce categories by completed order revenue (50 MB cap)."""
    safe_limit = max(1, min(int(limit), 20))
    sql = (
        "SELECT p.category AS category, "
        "COUNT(DISTINCT oi.order_id) AS orders, "
        "ROUND(SUM(oi.sale_price), 2) AS revenue_usd "
        f"FROM `{THELOOK_DATASET}.order_items` AS oi "
        f"JOIN `{THELOOK_DATASET}.products` AS p ON oi.product_id = p.id "
        "WHERE oi.status = 'Complete' "
        "GROUP BY p.category "
        "ORDER BY revenue_usd DESC "
        f"LIMIT {safe_limit}"
    )

    if _bq_client_override is not None:
        raw_rows = _bq_client_override.query(sql, maximum_bytes_billed=MAX_BYTES_BILLED)
        rows = [dict(row) for row in raw_rows[:safe_limit]]
        return {
            "dataset": THELOOK_DATASET,
            "maximum_bytes_billed": MAX_BYTES_BILLED,
            "rows": rows,
        }

    from google.cloud import bigquery

    project_id = os.environ.get("GOOGLE_CLOUD_PROJECT") or None
    client = bigquery.Client(project=project_id)
    job_config = bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES_BILLED)
    result_rows = client.query(sql, job_config=job_config).result()
    rows = [
        {
            "category": str(row["category"]),
            "orders": int(row["orders"]),
            "revenue_usd": round(float(row["revenue_usd"]), 2),
        }
        for row in result_rows
    ]
    return {
        "dataset": THELOOK_DATASET,
        "maximum_bytes_billed": MAX_BYTES_BILLED,
        "rows": rows,
    }


def check_thelook_return_policy(order_total_usd: float, days_since_delivery: int) -> dict[str, Any]:
    """Verify TheLook 30-day return eligibility and 500 USD supervisor approval threshold."""
    if order_total_usd < 0:
        raise ValueError("order_total_usd must be non-negative.")
    if days_since_delivery < 0:
        raise ValueError("days_since_delivery must be non-negative.")

    eligible = days_since_delivery <= 30
    requires_supervisor_approval = eligible and order_total_usd > 500.0
    if requires_supervisor_approval:
        status = "NEEDS_SUPERVISOR_APPROVAL"
    elif eligible:
        status = "ELIGIBLE"
    else:
        status = "INELIGIBLE_WINDOW_EXPIRED"

    return {
        "order_total_usd": round(float(order_total_usd), 2),
        "days_since_delivery": int(days_since_delivery),
        "policy_window_days": 30,
        "supervisor_threshold_usd": 500.0,
        "eligible": eligible,
        "requires_supervisor_approval": requires_supervisor_approval,
        "status": status,
    }


def _build_model() -> Gemini:
    """Route Gemini 3.x publisher models to `global` even when deployed in `us-central1`."""
    model_name = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash"
    model_location = os.environ.get("GEMINI_MODEL_LOCATION", "global").strip() or "global"
    return Gemini(model=model_name, client_kwargs={"location": model_location})


def _build_plugins() -> list[Any]:
    """Attach BigQueryAgentAnalyticsPlugin lazily when running live with a real project ID."""
    if os.environ.get("ADK_OFFLINE", "").strip().lower() in {"1", "true", "yes"}:
        return []
    project_id = os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
    if project_id.lower() in _PLACEHOLDER_PROJECTS:
        return []

    dataset_id = os.environ.get("BQ_ANALYTICS_DATASET", "agent_analytics").strip() or "agent_analytics"
    location = os.environ.get("BQ_ANALYTICS_LOCATION", "US").strip() or "US"
    gcs_bucket = os.environ.get("BQ_ANALYTICS_GCS_BUCKET", "").strip() or None
    return [
        BigQueryAgentAnalyticsPlugin(
            project_id=project_id,
            dataset_id=dataset_id,
            table_id="agent_events",
            location=location,
            config=BigQueryLoggerConfig(
                enable_otel_correlation=True,
                gcs_bucket_name=gcs_bucket,
            ),
        )
    ]


thelook_skill = load_skill_from_dir(SKILL_DIR)
skill_toolset = SkillToolset(skills=[thelook_skill])

root_agent = LlmAgent(
    name="thelook_analyst",
    model=_build_model(),
    description=(
        "Stage 4 production TheLook e-commerce analyst with read-only BigQuery KPI queries, "
        "return policy verification, and open Agent Skills."
    ),
    instruction=(
        "You are TheLook Analyst, a production e-commerce operations and finance assistant. "
        "Use `query_thelook_revenue_by_category` for category revenue rankings over "
        "`bigquery-public-data.thelook_ecommerce` and never propose mutating SQL. "
        "Use `check_thelook_return_policy` for every return or refund question, reporting "
        "`ELIGIBLE`, `NEEDS_SUPERVISOR_APPROVAL` (for eligible refunds over 500 USD), or "
        "`INELIGIBLE_WINDOW_EXPIRED` (past 30 days since delivery). "
        "Follow the `thelook-kpi-analyst` skill for KPI formatting and report exact numbers."
    ),
    tools=[query_thelook_revenue_by_category, check_thelook_return_policy, skill_toolset],
)

app = App(name="app", root_agent=root_agent, plugins=_build_plugins())
