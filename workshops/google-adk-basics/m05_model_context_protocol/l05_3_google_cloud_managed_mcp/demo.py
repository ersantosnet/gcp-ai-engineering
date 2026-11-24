#!/usr/bin/env python3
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
"""Lesson l05_3 6-stage CLI runner via `adk_lab.demo`."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from adk_lab.fakes import FakeBigQueryClient

if __package__:
    from . import agent as lesson_agent
else:
    import agent as lesson_agent

LESSON_DIR = Path(__file__).resolve().parent
APP_NAME = "l05_3_google_cloud_managed_mcp"
FORBIDDEN_WRITE_TOOLS = frozenset({"execute_sql", "drop_table", "execute_ddl", "create_table"})


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent


async def run_managed_mcp_turn(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Verify two-layer read-only BigQuery MCP configuration and execute a turn."""
    assert lesson_agent.BIGQUERY_MCP_URL == "https://bigquery.googleapis.com/mcp"
    allowed = set(lesson_agent.READONLY_BQ_MCP_TOOLS)
    assert "execute_sql_readonly" in allowed
    assert allowed.isdisjoint(FORBIDDEN_WRITE_TOOLS), "Mutating SQL tools must never be allowlisted"

    if offline:
        fake_bq = FakeBigQueryClient(project=cfg.project_id or "my-project-id")
        rows = fake_bq.query(
            "SELECT category, COUNT(*) AS products FROM products GROUP BY category LIMIT 3",
            maximum_bytes_billed=50_000_000,
        )
        print(fake_bq.format_rows(rows))

    runner = InMemoryRunner(agent=target, app_name=APP_NAME)
    await runner.session_service.create_session(
        app_name=APP_NAME,
        user_id="analyst_elena",
        session_id="managed_mcp_01",
    )
    events: list[Any] = []
    try:
        for prompt in prompts:
            msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
            async for ev in runner.run_async(
                user_id="analyst_elena",
                session_id="managed_mcp_01",
                new_message=msg,
                run_config=run_config,
            ):
                events.append(ev)
        fresh = await runner.session_service.get_session(
            app_name=APP_NAME,
            user_id="analyst_elena",
            session_id="managed_mcp_01",
        )
        return {"events": events, "state": dict(fresh.state) if fresh else {}, "extra": {}}
    finally:
        if not offline:
            await lesson_agent.bigquery_mcp_toolset.close()


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify read-only guardrails reject mutating SQL and exclude write tools."""
    assert "execute_sql" not in lesson_agent.READONLY_BQ_MCP_TOOLS
    if offline:
        fake_bq = FakeBigQueryClient(project=cfg.project_id or "my-project-id")
        try:
            fake_bq.query("DELETE FROM orders WHERE order_id = 1001")
        except PermissionError as exc:
            return (
                f"Confirmed read-only guardrail blocked mutating SQL ({exc}) and client "
                "`tool_filter` excludes write tools; IAM CEL `tool.isReadOnly == true` "
                "enforces the same boundary server-side (x-goog-user-project required)."
            )
        raise AssertionError("Expected PermissionError on mutating SQL")

    return (
        "Confirmed `tool_filter` exposes only read-only BigQuery MCP tools (`execute_sql_readonly`). "
        "Omitting `x-goog-user-project` or `roles/mcp.toolUser` triggers HTTP 403 at the Google Cloud MCP gateway."
    )


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=APP_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=[
            "Use the managed BigQuery MCP server to query top 3 product categories in "
            "bigquery-public-data.thelook_ecommerce.products with LIMIT 3."
        ],
        owner_tag="basics:l05_3",
        runner_fn=run_managed_mcp_turn,
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com", "bigquery.googleapis.com"),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
