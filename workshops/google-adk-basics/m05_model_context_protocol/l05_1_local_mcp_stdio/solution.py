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
"""Lesson l05_1 Reference Solution — Filtered Local FastMCP Stdio Toolset."""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Sequence
from pathlib import Path

from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from mcp import StdioServerParameters


def build_filtered_stdio_toolset(
    server_script: Path,
    allowed_tools: list[str],
) -> McpToolset:
    """Create a camelCase `McpToolset` over `StdioConnectionParams` with `tool_filter`."""
    if not server_script.is_file():
        raise FileNotFoundError(f"MCP server script not found: {server_script}")
    if not allowed_tools:
        raise ValueError("allowed_tools must contain at least one tool name.")
    return McpToolset(
        connection_params=StdioConnectionParams(
            server_params=StdioServerParameters(
                command=sys.executable,
                args=["-B", str(server_script)],
            ),
            timeout=15.0,
        ),
        tool_filter=list(allowed_tools),
    )


def run_checks() -> None:
    """Spawn local FastMCP over stdio, assert `tool_filter` works, and close cleanly."""

    async def _verify() -> None:
        script = Path(__file__).resolve().parent / "server.py"
        toolset = build_filtered_stdio_toolset(script, ["get_category_benchmark"])
        try:
            tools = await toolset.get_tools()
            names = [t.name for t in tools]
            assert names == ["get_category_benchmark"], f"Unexpected tools: {names}"
            print(f"[offline] l05_1 solution checks passed (discovered filtered tools={names}).")
        finally:
            await toolset.close()

    asyncio.run(_verify())


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify l05_1 reference solution.")
    parser.add_argument("--offline", action="store_true", help="Run deterministically offline.")
    parser.parse_known_args(argv)
    run_checks()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
