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
"""Lesson l05_1 6-stage CLI runner via `adk_lab.demo`."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from google.genai import types
from mcp import StdioServerParameters

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo

if __package__:
    from . import agent as lesson_agent
    from . import server as mcp_server
else:
    import agent as lesson_agent
    import server as mcp_server

LESSON_DIR = Path(__file__).resolve().parent
APP_NAME = "l05_1_local_mcp_stdio"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent


async def run_stdio_mcp_turn(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run local FastMCP stdio server end-to-end and close the subprocess cleanly."""
    _ = (cfg, offline)
    runner = InMemoryRunner(agent=target, app_name=APP_NAME)
    await runner.session_service.create_session(
        app_name=APP_NAME,
        user_id="analyst_elena",
        session_id="stdio_mcp_01",
    )
    events: list[Any] = []
    try:
        for prompt in prompts:
            msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
            async for event in runner.run_async(
                user_id="analyst_elena",
                session_id="stdio_mcp_01",
                new_message=msg,
                run_config=run_config,
            ):
                events.append(event)
        fresh = await runner.session_service.get_session(
            app_name=APP_NAME,
            user_id="analyst_elena",
            session_id="stdio_mcp_01",
        )
        return {"events": events, "state": dict(fresh.state) if fresh else {}, "extra": {}}
    finally:
        await lesson_agent.toolset.close()


async def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify unknown categories return structured errors and `tool_filter` restricts tools."""
    _ = (cfg, offline)
    err_payload = mcp_server.get_category_benchmark("NonExistentCategory")
    assert "error" in err_payload and "available" in err_payload

    filtered = McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=sys.executable,
                args=["-B", str(lesson_agent.SERVER_SCRIPT)],
            ),
            timeout=15.0,
        ),
        tool_filter=["list_thelook_categories"],
    )
    try:
        tools = await filtered.get_tools()
        names = [t.name for t in tools]
        assert names == ["list_thelook_categories"], f"Unexpected filtered tools: {names}"
    finally:
        await filtered.close()

    return (
        f"Confirmed unknown category returns structured error ({err_payload['error']}) and "
        "tool_filter=['list_thelook_categories'] hides get_category_benchmark with clean close()."
    )


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=APP_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Look up the TheLook target gross margin and return-rate SLA for Outerwear & Coats."],
        owner_tag="basics:l05_1",
        runner_fn=run_stdio_mcp_turn,
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
