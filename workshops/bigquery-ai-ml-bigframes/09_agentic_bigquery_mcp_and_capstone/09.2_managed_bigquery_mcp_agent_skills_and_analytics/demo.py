#!/usr/bin/env python3
# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Lesson 09.2 Demo: Managed BigQuery MCP, Agent Skills & BigQuery Agent Analytics.

Supports:
  --print-plan   Offline Managed MCP config, read-only tool_filter audit, and SQL guardrail check.
  --sql-dry-run  Live BigQuery dry-run byte estimation ($0 billed) over agent_events telemetry SQL.
  (default)      Guarded live BigQuery execution (`maximum_bytes_billed >= 50 MiB`).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from google.adk.plugins.bigquery_agent_analytics_plugin import BigQueryAgentAnalyticsPlugin
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.ledger import record_resource  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

HOSTED_BIGQUERY_MCP_URL = "https://bigquery.googleapis.com/mcp"
MCP_OAUTH_SCOPE = "https://www.googleapis.com/auth/bigquery"
MCP_REQUIRED_IAM_ROLES: tuple[str, ...] = (
    "roles/mcp.toolUser",
    "roles/bigquery.jobUser",
    "roles/bigquery.dataViewer",
)
# Strictly exclude `execute_sql` (the sole read-write BigQuery MCP tool).
READONLY_MCP_TOOLS: tuple[str, ...] = (
    "list_dataset_ids",
    "get_dataset_info",
    "list_table_ids",
    "get_table_info",
    "execute_sql_readonly",
    "get_query_results",
    "get_job",
)
MCP_PLATFORM_CAPS: dict[str, Any] = {
    "query_timeout_minutes": 3,
    "max_inline_rows": 3_000,
    "google_drive_external_tables_supported": False,
    "gql_in_execute_sql_readonly_supported": False,
    "mutating_tool_blocked": "execute_sql",
}

DEMO_STEPS: tuple[tuple[str, str, bool], ...] = (
    (
        "create_demo_agent_telemetry_summary",
        """
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.demo_agent_telemetry_summary` AS
SELECT
  COALESCE(agent, 'unknown_agent') AS agent_name,
  COALESCE(event_type, 'UNKNOWN') AS event_type,
  COUNT(*) AS event_count,
  COUNT(DISTINCT session_id) AS unique_sessions,
  MIN(timestamp) AS first_seen_ts,
  MAX(timestamp) AS last_seen_ts
FROM `${PROJECT_ID}.${BQ_DATASET}.agent_events`
GROUP BY agent_name, event_type
""".strip(),
        False,
    ),
    (
        "mcp_safe_agent_telemetry_rollup",
        """
SELECT
  agent_name,
  event_type,
  event_count,
  unique_sessions,
  last_seen_ts
FROM `${PROJECT_ID}.${BQ_DATASET}.demo_agent_telemetry_summary`
ORDER BY event_count DESC
LIMIT 25
""".strip(),
        True,
    ),
    (
        "mcp_safe_trace_reconstruction",
        """
SELECT
  session_id,
  trace_id,
  event_type,
  agent,
  timestamp,
  JSON_VALUE(attributes, '$.tool_name') AS tool_name,
  SAFE_CAST(JSON_VALUE(attributes, '$.latency_ms') AS FLOAT64) AS latency_ms
FROM `${PROJECT_ID}.${BQ_DATASET}.agent_events`
ORDER BY timestamp DESC
LIMIT 25
""".strip(),
        True,
    ),
    (
        "mcp_safe_support_arr_rollup",
        """
SELECT
  product_area,
  customer_tier,
  COUNT(*) AS ticket_count,
  ROUND(SUM(arr_usd), 2) AS total_arr_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
GROUP BY product_area, customer_tier
ORDER BY total_arr_usd DESC
LIMIT 20
""".strip(),
        True,
    ),
)


def build_readonly_bigquery_mcp_toolset(access_token: str | None = None) -> McpToolset:
    """Build an ADK 2.15.0 `McpToolset` locked to Google's Hosted BigQuery MCP read-only tools."""
    headers = {"Authorization": f"Bearer {access_token}"} if access_token else {}
    return McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=HOSTED_BIGQUERY_MCP_URL,
            headers=headers,
            timeout=30.0,
        ),
        tool_filter=list(READONLY_MCP_TOOLS),
    )


def build_agent_analytics_plugin(cfg: BqAiConfig) -> BigQueryAgentAnalyticsPlugin:
    """Configure `BigQueryAgentAnalyticsPlugin` for async gRPC streaming to `agent_events`."""
    project_id = cfg.project_id if cfg.is_valid_project else "my-project-id"
    return BigQueryAgentAnalyticsPlugin(
        project_id=project_id,
        dataset_id=cfg.bq_dataset,
        table_id="agent_events",
        location=cfg.bq_location,
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 09.2 Demo: Managed BigQuery MCP, Agent Skills & Agent Analytics."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--print-plan",
        action="store_true",
        help="Inspect Managed MCP config, tool_filter, and validated SQL offline.",
    )
    mode.add_argument(
        "--sql-dry-run",
        action="store_true",
        help="Run free live BigQuery dry-run byte estimation on every SQL step.",
    )
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    print("=== Lesson 09.2 Demo Plan (Managed BigQuery MCP & Agent Analytics) ===")
    mcp_toolset = build_readonly_bigquery_mcp_toolset()
    analytics_plugin = build_agent_analytics_plugin(cfg)
    assert "execute_sql_readonly" in list(mcp_toolset.tool_filter or ())
    assert "execute_sql" not in list(mcp_toolset.tool_filter or ())
    plan_summary = {
        "mcp_endpoint": HOSTED_BIGQUERY_MCP_URL,
        "transport": "Streamable HTTP (StreamableHTTPConnectionParams)",
        "oauth_scope": MCP_OAUTH_SCOPE,
        "required_iam_roles": list(MCP_REQUIRED_IAM_ROLES),
        "readonly_tool_filter": list(READONLY_MCP_TOOLS),
        "platform_caps": MCP_PLATFORM_CAPS,
        "agent_skills": [
            "npx skills add google/skills --skill bigquery-basics",
            "npx skills add google/skills --skill bigquery-ai-ml",
        ],
        "analytics_plugin_table": f"{cfg.bq_dataset}.{analytics_plugin.table_id}",
    }
    print(json.dumps(plan_summary, indent=2))
    for idx, (step_name, raw_sql, readonly) in enumerate(DEMO_STEPS, start=1):
        rendered = render_sql_template(raw_sql, cfg)
        guard = validate_sql_guardrails(
            rendered,
            location=cfg.bq_location,
            readonly_only=readonly,
        )
        if not guard.ok:
            raise ValueError(f"Guardrail failure in {step_name}: {guard.errors}")
        print(f"\n--- Step {idx}: {step_name} [readonly={readonly}, guard=OK] ---")
        print(rendered)
    finops = estimate_workload_cost(bytes_scanned=10_485_760, tables_referenced=1)
    print(f"\nReference FinOps Estimate: {finops.format_summary()}")
    return 0


def run_dry_run(cfg: BqAiConfig) -> int:
    print(
        f"=== Lesson 09.2 SQL Dry-Run ($0 Billed) · project={mask_identifier(cfg.project_id)} ==="
    )
    deferred_views = {"mcp_safe_agent_telemetry_rollup"}
    total_bytes = 0
    for idx, (step_name, raw_sql, readonly) in enumerate(DEMO_STEPS, start=1):
        if step_name in deferred_views:
            print(
                f"Step {idx} ({step_name}): deferred in --sql-dry-run until Step 1 "
                "`demo_agent_telemetry_summary` exists live."
            )
            continue
        est = dry_run_query(raw_sql, cfg, readonly_only=readonly)
        total_bytes += est.total_bytes_processed
        print(
            f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
            f"floor={est.billed_bytes_floor:,} | est_usd=${est.estimated_usd:.6f}"
        )
    print(f"Total dry-run bytes across independent steps: {total_bytes:,}")
    return 0


def run_live(cfg: BqAiConfig) -> int:
    print(f"=== Lesson 09.2 Live Execution · project={mask_identifier(cfg.project_id)} ===")
    mcp_toolset = build_readonly_bigquery_mcp_toolset()
    analytics_plugin = build_agent_analytics_plugin(cfg)
    print(
        f"Configured McpToolset ({HOSTED_BIGQUERY_MCP_URL}, "
        f"{len(list(mcp_toolset.tool_filter or ()))} read-only tools) and "
        f"BigQueryAgentAnalyticsPlugin (table={analytics_plugin.table_id})"
    )
    for idx, (step_name, raw_sql, readonly) in enumerate(DEMO_STEPS, start=1):
        result = execute_query_guarded(
            raw_sql,
            cfg,
            max_bytes_billed=cfg.max_bytes_billed,
            readonly_only=readonly,
        )
        rows = [dict(r) for r in result] if result is not None else []
        print(f"\nStep {idx} ({step_name}): returned {len(rows)} row(s)")
        for row in rows[:5]:
            print(" ", row)
        if step_name == "create_demo_agent_telemetry_summary":
            record_resource(
                "bq_view",
                f"{cfg.project_id}.{cfg.bq_dataset}.demo_agent_telemetry_summary",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "09.2", "scope": "demo"},
            )
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        return run_print_plan(BqAiConfig.from_env())
    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        return run_dry_run(cfg)
    return run_live(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
