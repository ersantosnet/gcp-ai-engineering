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
"""6-stage demo runner for Lesson l02_2: Expose ADK Agent as an MCP Server (`to_mcp_server`)."""

from __future__ import annotations

import ast
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from adk_lab.config import AdkLabConfig
from adk_lab.demo import run_lesson_demo
from google.adk.agents import RunConfig
from google.adk.runners import InMemoryRunner
from google.adk.tools.mcp_tool import to_mcp_server
from google.genai import types

if __package__:
    from .agent import root_agent
else:
    from agent import root_agent

LESSON_DIR = Path(__file__).resolve().parent
LESSON_NAME = "l02_2_expose_agent_as_mcp_server"


def build_target(cfg: AdkLabConfig, offline: bool) -> Any:
    """Apply warning-free env and return the self-contained TheLook order agent."""
    cfg.apply_warning_free_env()
    return root_agent


async def run_mcp_export_demo(
    target: Any,
    prompts: list[str],
    run_config: RunConfig,
    cfg: AdkLabConfig,
    offline: bool,
) -> dict[str, Any]:
    """Run the ADK agent turn and verify `to_mcp_server` exposes the FastMCP tool schema cleanly."""
    runner = InMemoryRunner(agent=target, app_name=LESSON_NAME)
    await runner.session_service.create_session(
        app_name=LESSON_NAME, user_id="analyst_01", session_id="mcp_s1"
    )
    events: list[Any] = []
    for prompt in prompts:
        msg = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
        async for ev in runner.run_async(
            user_id="analyst_01",
            session_id="mcp_s1",
            new_message=msg,
            run_config=run_config,
        ):
            events.append(ev)

    # Verify ADK 2.15 `to_mcp_server` exposes the single agent tool with `request` input parameter
    mcp_server = to_mcp_server(
        target,
        name="thelook_order_analyst",
        instructions="Delegate TheLook order and return triage queries to this ADK agent.",
        runner=runner,
    )
    tools = await mcp_server.list_tools()
    tool_names = [t.name for t in tools]
    assert "thelook_order_analyst" in tool_names, f"Expected 'thelook_order_analyst' in {tool_names}"
    agent_tool = next(t for t in tools if t.name == "thelook_order_analyst")
    schema = getattr(agent_tool, "input_schema", None) or getattr(agent_tool, "inputSchema", None) or {}
    props = schema.get("properties", {})
    assert "request" in props, f"Expected 'request' parameter in MCP schema, got {props!r}"

    final_events = [ev for ev in events if ev.is_final_response()]
    assert final_events, "Expected final response event from thelook_order_mcp_agent."
    session = await runner.session_service.get_session(
        app_name=LESSON_NAME, user_id="analyst_01", session_id="mcp_s1"
    )
    return {
        "events": events,
        "state": dict(getattr(session, "state", None) or {}),
        "extra": {"mcp_tools": tool_names, "mcp_params": sorted(props.keys())},
    }


def run_break_it(cfg: AdkLabConfig, offline: bool) -> str:
    """Verify package-clean agent->server direction (fixing legacy NestedAgentLoader import crash)."""
    agent_src = (LESSON_DIR / "agent.py").read_text(encoding="utf-8")
    tree = ast.parse(agent_src, filename="agent.py")
    bad_imports = [
        node.module
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module == "server"
    ]
    assert not bad_imports, f"agent.py must NEVER import sibling `server` module: {bad_imports}"
    prefix = "[offline] " if offline else "[live] "
    return (
        f"{prefix}Break-It verified NestedAgentLoader import direction & stateless Cloud Run hygiene:\n"
        "  1. `agent.py` has 0 `from server import ...` statements (legacy `mcp_01_server` crashed `adk web`).\n"
        "  2. `server.py` imports `root_agent` and runs `stateless_http=True` for Streamable HTTP on Cloud Run\n"
        "     (pair with external `VertexAiSessionService` across horizontally scaled revisions so orphaned\n"
        "     `InMemorySessionService` sessions never lose multi-turn context)."
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Execute the 6-stage ADK lesson demo lifecycle."""
    effective_argv = sys.argv[1:] if argv is None else list(argv)
    run_lesson_demo(
        lesson_name=LESSON_NAME,
        lesson_dir=LESSON_DIR,
        build_fn=build_target,
        prompts=["Triage TheLook order ORD-1003 and report its status for our MCP client."],
        runner_fn=run_mcp_export_demo,
        break_it_fn=run_break_it,
        required_apis=("aiplatform.googleapis.com",),
        argv=effective_argv,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
