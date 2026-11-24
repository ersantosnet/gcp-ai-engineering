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
"""Lesson l05_2 6-stage CLI runner via `adk_lab.demo`."""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from google.adk.agents import RunConfig
from google.adk.agents.invocation_context import InvocationContext
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.runners import InMemoryRunner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo

if __package__:
    from . import agent as lesson_agent
    from . import server as mcp_server
else:
    import agent as lesson_agent
    import server as mcp_server

LESSON_DIR = Path(__file__).resolve().parent
APP_NAME = "l05_2_remote_mcp_on_cloud_run"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    _ = (cfg, offline)
    return lesson_agent.root_agent


async def run_remote_mcp_turn(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run Streamable HTTP MCP agent (stubbed cleanly by patch_agent_models offline)."""
    _ = cfg
    parsed = urlparse(lesson_agent.MCP_HTTP_URL)
    assert parsed.port != 8000, "Local MCP server must never bind :8000 (reserved for adk web)"
    assert parsed.path.endswith("/mcp"), "Streamable HTTP MCP URL must target /mcp"

    if offline:
        sample = mcp_server.get_regional_revenue_summary("United States")
        assert sample["top_category"] == "Outerwear & Coats"
        print(f"[offline] Verified FastMCP server handler locally: {sample}")

        svc = InMemorySessionService()
        sess = await svc.create_session(app_name=APP_NAME, user_id="u1", session_id="mcp_hdr_01")
        ro_ctx = ReadonlyContext(
            InvocationContext(invocation_id="inv_hdr", agent=target, session=sess, session_service=svc)
        )
        if not lesson_agent.MCP_HTTP_URL.startswith("https://"):
            hdrs = lesson_agent.cloud_run_id_token_headers(ro_ctx)
            assert hdrs == {"X-ADK-Session-Id": "mcp_hdr_01"}
            print(f"[offline] Verified loopback header_provider output: {hdrs}")

    runner = InMemoryRunner(agent=target, app_name=APP_NAME)
    await runner.session_service.create_session(
        app_name=APP_NAME,
        user_id="analyst_elena",
        session_id="remote_mcp_01",
    )
    events: list[Any] = []
    try:
        for prompt in prompts:
            msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
            async for ev in runner.run_async(
                user_id="analyst_elena",
                session_id="remote_mcp_01",
                new_message=msg,
                run_config=run_config,
            ):
                events.append(ev)
        fresh = await runner.session_service.get_session(
            app_name=APP_NAME,
            user_id="analyst_elena",
            session_id="remote_mcp_01",
        )
        return {"events": events, "state": dict(fresh.state) if fresh else {}, "extra": {}}
    finally:
        if not offline:
            await lesson_agent.toolset.close()


def break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Validate port-collision and Cloud Run least-privilege authentication guards."""
    _ = (cfg, offline)
    parsed = urlparse(lesson_agent.MCP_HTTP_URL)
    assert parsed.port != 8000
    assert parsed.hostname in {"127.0.0.1", "localhost"} or parsed.scheme == "https"
    return (
        f"Confirmed Streamable HTTP MCP URL `{lesson_agent.MCP_HTTP_URL}` avoids the `:8000` "
        "clash with `adk web`. On Cloud Run, deploy with `--no-allow-unauthenticated` and grant "
        "`roles/run.invoker` to the agent service account rather than exposing public endpoints."
    )


def main(argv: Sequence[str] | None = None) -> int:
    cli_args = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=APP_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Fetch United States Q4 revenue summary from the remote Streamable HTTP MCP server."],
        owner_tag="basics:l05_2",
        runner_fn=run_remote_mcp_turn,
        break_it_fn=break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=cli_args,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
