# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""6-stage demo for Lesson l04_4: Read-only Conversational Analytics with DataAgentToolset."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient
from google.adk.tools.data_agent import DataAgentToolset
from google.adk.tools.data_agent.config import DataAgentToolConfig

if __package__:
    from .agent import root_agent
else:
    from agent import root_agent

LESSON_DIR = Path(__file__).resolve().parent
OWNER_TAG = "l04_4_data_agents"
PROMPTS = (
    "Ask the TheLook Conversational Analytics data agent for the top 3 revenue categories.",
)


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Return offline FakeBigQueryClient-backed data agent tool or live DataAgentToolset agent."""
    if not offline:
        return root_agent.model_copy(deep=True)

    bq = FakeBigQueryClient(project=cfg.project_id or "my-project-id")

    def ask_data_agent(question: str) -> dict[str, Any]:
        """Offline read-only Conversational Analytics proxy querying seeded TheLook revenue_by_category."""
        rows = bq.query(
            "SELECT category, orders, revenue_usd FROM bigquery-public-data.thelook_ecommerce.order_items GROUP BY category",
            maximum_bytes_billed=100_000_000,
        )
        return {
            "mode": "[offline]",
            "question": question,
            "data_agent": "thelook-kpi-data-agent",
            "rows": rows,
            "summary": bq.format_rows(rows),
        }

    return root_agent.model_copy(update={"tools": [ask_data_agent]}, deep=True)


async def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify DataAgentToolset(enable_data_agent_modification=False) exposes ONLY 3 read-only tools."""
    prefix = "[offline] " if offline else "[live] "
    toolset = DataAgentToolset(
        data_agent_tool_config=DataAgentToolConfig(
            max_query_result_rows=50,
            enable_data_agent_modification=False,
            location=cfg.region,
        )
    )
    tools = await toolset.get_tools()
    names = sorted(t.name for t in tools)
    expected = ["ask_data_agent", "get_data_agent_info", "list_accessible_data_agents"]
    mutating = {"create_data_agent", "update_data_agent", "delete_data_agent"}
    assert names == expected, f"Expected read-only tools {expected}, got {names}"
    assert mutating.isdisjoint(names), f"Mutating tools leaked: {mutating & set(names)}"
    return f"{prefix}Break-It PASS: enable_data_agent_modification=False exposed strictly 3 read-only tools: {names}."


def main(argv: Sequence[str] | None = None) -> int:
    run_lesson_demo(
        lesson_name="l04_4_conversational_analytics_data_agents",
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=PROMPTS,
        owner_tag=OWNER_TAG,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=sys.argv[1:] if argv is None else list(argv),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
