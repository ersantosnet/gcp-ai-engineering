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
"""Lesson 09.2 Solution: Read-Only Managed MCP Toolset & Agent Analytics Health View.

Uses `solution_` prefixed BigQuery views so concurrent runs never collide with `demo_`.
"""

from __future__ import annotations

import argparse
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
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import (  # noqa: E402
    dry_run_query,
    execute_query_guarded,
    render_sql_template,
)

HOSTED_BIGQUERY_MCP_URL = "https://bigquery.googleapis.com/mcp"
READONLY_MCP_TOOL_FILTER: list[str] = [
    "list_dataset_ids",
    "get_dataset_info",
    "list_table_ids",
    "get_table_info",
    "execute_sql_readonly",
    "get_query_results",
    "get_job",
]


def build_hardened_mcp_and_analytics_config(cfg: BqAiConfig) -> dict[str, Any]:
    """Return read-only Managed BigQuery MCP toolset, analytics plugin, and SQL steps."""
    mcp_toolset = McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url=HOSTED_BIGQUERY_MCP_URL,
            timeout=30.0,
        ),
        tool_filter=list(READONLY_MCP_TOOL_FILTER),
    )
    analytics_plugin = BigQueryAgentAnalyticsPlugin(
        project_id=cfg.project_id if cfg.is_valid_project else "my-project-id",
        dataset_id=cfg.bq_dataset,
        table_id="agent_events",
        location=cfg.bq_location,
    )
    steps: list[tuple[str, str, bool]] = [
        (
            "create_solution_agent_health_view",
            """
CREATE OR REPLACE VIEW `${PROJECT_ID}.${BQ_DATASET}.solution_agent_health_view` AS
SELECT
  COALESCE(agent, 'unknown_agent') AS agent_name,
  COUNT(*) AS total_events,
  COUNTIF(UPPER(COALESCE(event_type, '')) LIKE '%ERROR%') AS error_events,
  ROUND(
    SAFE_DIVIDE(
      COUNTIF(UPPER(COALESCE(event_type, '')) LIKE '%ERROR%'),
      COUNT(*)
    ) * 100.0,
    2
  ) AS error_rate_pct,
  ROUND(
    AVG(SAFE_CAST(JSON_VALUE(attributes, '$.latency_ms') AS FLOAT64)),
    2
  ) AS avg_latency_ms
FROM `${PROJECT_ID}.${BQ_DATASET}.agent_events`
GROUP BY agent_name
""".strip(),
            False,
        ),
        (
            "query_solution_agent_health_view",
            """
SELECT
  agent_name,
  total_events,
  error_events,
  error_rate_pct,
  avg_latency_ms
FROM `${PROJECT_ID}.${BQ_DATASET}.solution_agent_health_view`
ORDER BY total_events DESC
LIMIT 20
""".strip(),
            True,
        ),
        (
            "verify_readonly_support_rollup",
            """
SELECT
  customer_tier,
  COUNT(*) AS ticket_count,
  ROUND(SUM(arr_usd), 2) AS total_arr_usd
FROM `${PROJECT_ID}.${BQ_DATASET}.support_tickets`
GROUP BY customer_tier
ORDER BY total_arr_usd DESC
LIMIT 10
""".strip(),
            True,
        ),
    ]
    return {
        "mcp_toolset": mcp_toolset,
        "analytics_plugin": analytics_plugin,
        "steps": steps,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Lesson 09.2 Solution Runner.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--print-plan", action="store_true", help="Render MCP & SQL plan offline.")
    mode.add_argument("--sql-dry-run", action="store_true", help="Run live BigQuery dry-run.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        cfg = BqAiConfig.from_env()
        bundle = build_hardened_mcp_and_analytics_config(cfg)
        tool_filter = list(bundle["mcp_toolset"].tool_filter or ())
        assert "execute_sql_readonly" in tool_filter
        assert "execute_sql" not in tool_filter
        assert bundle["analytics_plugin"].table_id == "agent_events"
        print("=== Lesson 09.2 Solution Plan (Offline) ===")
        print(f"MCP Endpoint: {HOSTED_BIGQUERY_MCP_URL} | Read-only tools: {tool_filter}")
        for idx, (step_name, raw_sql, readonly) in enumerate(bundle["steps"], start=1):
            rendered = render_sql_template(raw_sql, cfg)
            guard = validate_sql_guardrails(
                rendered,
                location=cfg.bq_location,
                readonly_only=readonly,
            )
            assert guard.ok, f"Guardrail violation in {step_name}: {guard.errors}"
            print(f"\n--- Step {idx}: {step_name} [readonly={readonly}, guard=OK] ---")
            print(rendered)
        return 0

    cfg = verify_gcp_preflight(check_live_apis=False)
    bundle = build_hardened_mcp_and_analytics_config(cfg)
    steps = bundle["steps"]
    if args.sql_dry_run:
        print(f"=== Lesson 09.2 Solution Dry-Run · project={mask_identifier(cfg.project_id)} ===")
        deferred_views = {"query_solution_agent_health_view"}
        for idx, (step_name, raw_sql, readonly) in enumerate(steps, start=1):
            if step_name in deferred_views:
                print(
                    f"Step {idx} ({step_name}): deferred in --sql-dry-run until Step 1 "
                    "`solution_agent_health_view` exists live."
                )
                continue
            est = dry_run_query(raw_sql, cfg, readonly_only=readonly)
            print(
                f"Step {idx} ({step_name}): bytes={est.total_bytes_processed:,} | "
                f"est_usd=${est.estimated_usd:.6f}"
            )
        return 0

    print(f"=== Lesson 09.2 Solution Live Run · project={mask_identifier(cfg.project_id)} ===")
    support_rows: list[dict[str, Any]] = []
    for idx, (step_name, raw_sql, readonly) in enumerate(steps, start=1):
        res = execute_query_guarded(
            raw_sql,
            cfg,
            max_bytes_billed=cfg.max_bytes_billed,
            readonly_only=readonly,
        )
        rows = [dict(r) for r in res] if res is not None else []
        print(f"Step {idx} ({step_name}): {len(rows)} row(s)")
        if step_name == "create_solution_agent_health_view":
            record_resource(
                "bq_view",
                f"{cfg.project_id}.{cfg.bq_dataset}.solution_agent_health_view",
                owner_tag=cfg.owner_tag,
                metadata={"lesson": "09.2", "scope": "solution"},
            )
        elif step_name == "verify_readonly_support_rollup":
            support_rows = rows

    assert len(support_rows) >= 1, "Expected at least one support tier rollup row."
    print(f"Solution verified ({len(support_rows)} support tiers, read-only MCP filter enforced).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
