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
"""Reference solution for Lesson l02_2: Expose an ADK Agent via `to_mcp_server`."""

from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Any

from adk_lab.offline import is_offline_mode, offline_mode_context
from google.adk.tools.mcp_tool import to_mcp_server

if __package__:
    from .agent import root_agent
else:
    from agent import root_agent


def build_thelook_mcp_server(agent: Any, server_name: str = "thelook_order_analyst") -> Any:
    """Wrap `agent` in ADK 2.15's FastMCP server adapter."""
    return to_mcp_server(
        agent,
        name=server_name,
        instructions="Delegate TheLook order lookup and return-anomaly triage queries to this ADK agent.",
    )


async def run_checks() -> None:
    """Assert `list_tools()` exposes the single named agent tool with schema parameter `request`."""
    server = build_thelook_mcp_server(root_agent, server_name="thelook_order_analyst")
    tools = await server.list_tools()
    assert len(tools) == 1, f"Expected 1 exposed agent MCP tool, got {len(tools)}"
    tool = tools[0]
    assert tool.name == "thelook_order_analyst"
    assert (tool.description or "").strip(), "Expected non-empty MCP tool description."
    schema = getattr(tool, "input_schema", None) or getattr(tool, "inputSchema", None) or {}
    props = schema.get("properties", {})
    assert "request" in props, f"Expected 'request' schema field, got {props!r}"
    print("[offline] l02_2 solution checks passed (to_mcp_server tool schema verified).")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify l02_2 solution.")
    parser.add_argument("--offline", action="store_true")
    args, _ = parser.parse_known_args()
    offline = bool(args.offline or is_offline_mode())
    if not offline:
        print(
            "[ERROR] This deterministic solution self-check requires --offline (or ADK_OFFLINE=1); "
            "run demo.py for live Google Cloud execution.",
            file=sys.stderr,
        )
        return 2
    with offline_mode_context(True):
        asyncio.run(run_checks())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
