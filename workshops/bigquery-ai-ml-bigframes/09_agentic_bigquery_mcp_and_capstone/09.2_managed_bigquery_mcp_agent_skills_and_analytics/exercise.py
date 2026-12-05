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
"""Lesson 09.2 Exercise: Read-Only Managed MCP Toolset & Agent Analytics Health View.

Complete the TODO functions below, then compare against `solution.py`.
Run `--print-plan` to inspect the exercise scaffold offline.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

WORKSHOP_ROOT = Path(__file__).resolve().parents[2]
if str(WORKSHOP_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSHOP_ROOT))

from bq_ai_lab.config import BqAiConfig  # noqa: E402
from bq_ai_lab.sql_runner import render_sql_template  # noqa: E402


def build_hardened_mcp_and_analytics_config(cfg: BqAiConfig) -> dict[str, Any]:
    """Return a validated Managed BigQuery MCP toolset + `BigQueryAgentAnalyticsPlugin` bundle.

    TODO:
      1. Instantiate `McpToolset` with `StreamableHTTPConnectionParams(url="https://bigquery.googleapis.com/mcp")`
         and a `tool_filter` including `execute_sql_readonly` while strictly excluding `execute_sql`.
      2. Instantiate `BigQueryAgentAnalyticsPlugin` targeting `cfg.bq_dataset` and table `agent_events`.
      3. Return SQL steps defining `solution_agent_health_view` and bounded read-only queries (`LIMIT <= 20`).
    """
    raise NotImplementedError(
        "TODO (Lesson 09.2): Implement build_hardened_mcp_and_analytics_config(cfg) "
        "excluding `execute_sql` from McpToolset.tool_filter and wiring BigQueryAgentAnalyticsPlugin. "
        "See exercise.sql and solution.py for guidance."
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lesson 09.2 Exercise Scaffold.")
    parser.add_argument(
        "--print-plan",
        action="store_true",
        help="Print exercise objectives and exercise.sql skeleton offline.",
    )
    args = parser.parse_args(argv)
    cfg = BqAiConfig.from_env()
    if args.print_plan:
        sql_text = Path(__file__).with_name("exercise.sql").read_text(encoding="utf-8")
        print("=== Lesson 09.2 Exercise Plan ===")
        print("Target Managed MCP Endpoint: https://bigquery.googleapis.com/mcp (Streamable HTTP)")
        print("Forbidden mutating tool in read-only agents: execute_sql")
        print(render_sql_template(sql_text, cfg))
        return 0

    build_hardened_mcp_and_analytics_config(cfg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
