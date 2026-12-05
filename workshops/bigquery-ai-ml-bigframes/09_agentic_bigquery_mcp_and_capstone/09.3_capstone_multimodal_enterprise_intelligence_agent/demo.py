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
"""Lesson 09.3 Capstone Demo Runner: Multimodal Enterprise Intelligence Agent.

Supports:
  --print-plan   Offline Workflow graph inspection, MCP filter audit, and SQL validation.
  --sql-dry-run  Live BigQuery dry-run byte estimation ($0 billed) across capstone SQL steps.
  (default)      Live capstone execution with Showcase Studio (127.0.0.1:8091) launch info.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

LESSON_DIR = Path(__file__).resolve().parent
WORKSHOP_ROOT = LESSON_DIR.parents[1]
for _p in (str(WORKSHOP_ROOT), str(LESSON_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from bq_ai_lab.config import BqAiConfig, mask_identifier  # noqa: E402
from bq_ai_lab.preflight import verify_gcp_preflight  # noqa: E402
from bq_ai_lab.pricing import estimate_workload_cost  # noqa: E402
from bq_ai_lab.sql_guard import validate_sql_guardrails  # noqa: E402
from bq_ai_lab.sql_runner import dry_run_query, render_sql_template  # noqa: E402
from solution import (  # noqa: E402
    CAPSTONE_SQL_TEMPLATES,
    CAPSTONE_STUDIO_URL,
    HOSTED_BIGQUERY_MCP_URL,
    READONLY_MCP_TOOLS,
    build_capstone_tools,
    build_capstone_workflow,
    run_capstone,
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Lesson 09.3 Capstone Demo: Multimodal Enterprise Intelligence Agent."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--print-plan",
        action="store_true",
        help="Inspect Workflow graph, MCP read-only filter, and capstone SQL offline.",
    )
    mode.add_argument(
        "--sql-dry-run",
        action="store_true",
        help="Estimate bytes scanned ($0 billed) on capstone SQL templates via live BigQuery.",
    )
    parser.add_argument(
        "--prompt",
        default="Summarize ACME Q4 gross margin expansion and next-6h grid load forecast.",
        help="Prompt for live capstone workflow execution.",
    )
    return parser.parse_args(argv)


def run_print_plan(cfg: BqAiConfig) -> int:
    tools = build_capstone_tools(cfg)
    workflow = build_capstone_workflow(cfg, tools=tools)
    print("=== Lesson 09.3 Capstone Demo Plan (Offline) ===")
    print(
        json.dumps(
            {
                "workflow_name": workflow.name,
                "graph_nodes": [n.name for n in workflow.graph.nodes] if workflow.graph else [],
                "tools": [t._get_declaration().name for t in tools],
                "mcp_endpoint": HOSTED_BIGQUERY_MCP_URL,
                "mcp_tool_filter": list(READONLY_MCP_TOOLS),
                "studio_url": CAPSTONE_STUDIO_URL,
            },
            indent=2,
        )
    )
    for name, raw_sql in CAPSTONE_SQL_TEMPLATES.items():
        rendered = render_sql_template(raw_sql, cfg)
        guard = validate_sql_guardrails(rendered, location=cfg.bq_location, readonly_only=True)
        if not guard.ok:
            raise ValueError(f"Guardrail failure in {name}: {guard.errors}")
        print(f"\n--- Capstone SQL: {name} [readonly=True, guard=OK] ---")
        print(rendered)
    finops = estimate_workload_cost(
        bytes_scanned=20_971_520,
        tables_referenced=3,
        docai_pages=2,
        prompt_tokens=1_800,
        output_tokens=450,
        model=cfg.gemini_model,
        rank_records=50,
        tabfm_rows=120,
    )
    print(f"\nReference Capstone Turn FinOps Estimate: {finops.format_summary()}")
    print(f"Launch Showcase Studio interactively: python -m studio.app ({CAPSTONE_STUDIO_URL})")
    return 0


def run_dry_run(cfg: BqAiConfig, prompt: str) -> int:
    print(
        f"=== Lesson 09.3 Capstone SQL Dry-Run ($0 Billed) · project={mask_identifier(cfg.project_id)} ==="
    )
    total_bytes = 0
    for name, raw_sql in CAPSTONE_SQL_TEMPLATES.items():
        params = {"search_query": prompt} if "@search_query" in raw_sql else None
        est = dry_run_query(raw_sql, cfg, params=params, readonly_only=True)
        total_bytes += est.total_bytes_processed
        print(
            f"Template ({name}): bytes={est.total_bytes_processed:,} | "
            f"floor={est.billed_bytes_floor:,} | est_usd=${est.estimated_usd:.6f}"
        )
    print(f"Total dry-run bytes: {total_bytes:,}")
    return 0


def run_live(cfg: BqAiConfig, prompt: str) -> int:
    print(f"=== Lesson 09.3 Capstone Live Run · project={mask_identifier(cfg.project_id)} ===")
    outcome = run_capstone(prompt, cfg)
    print(
        json.dumps(
            {
                "workflow_name": outcome["workflow_name"],
                "graph_nodes": outcome["graph_nodes"],
                "allowed": outcome["allowed"],
                "stage": outcome["stage"],
                "answer": outcome["answer"],
                "agent_events_count": len(outcome["agent_events"]),
                "studio_url": outcome["studio_url"],
                "teardown_remaining_active": outcome["teardown_remaining_active"],
            },
            indent=2,
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.print_plan:
        return run_print_plan(BqAiConfig.from_env())
    cfg = verify_gcp_preflight(check_live_apis=False)
    if args.sql_dry_run:
        return run_dry_run(cfg, args.prompt)
    return run_live(cfg, args.prompt)


if __name__ == "__main__":
    raise SystemExit(main())
