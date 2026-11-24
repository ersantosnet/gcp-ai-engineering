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
"""Lesson l05_1 Exercise — Filtered Local FastMCP Stdio Toolset."""

from __future__ import annotations

from pathlib import Path

from google.adk.tools.mcp_tool import McpToolset


def build_filtered_stdio_toolset(
    server_script: Path,
    allowed_tools: list[str],
) -> McpToolset:
    """TODO 1: Create a camelCase `McpToolset` over `StdioConnectionParams` with `tool_filter`.

    Requirements:
      - Validate `server_script.is_file()` and `len(allowed_tools) >= 1`.
      - Use `StdioConnectionParams(server_params=StdioServerParameters(...), timeout=15.0)`.
      - Pass `tool_filter=allowed_tools`.
    """
    raise NotImplementedError("TODO 1: Implement build_filtered_stdio_toolset().")


def run_checks() -> None:
    """Run exercise assertions (raises NotImplementedError until implemented)."""
    script = Path(__file__).resolve().parent / "server.py"
    build_filtered_stdio_toolset(script, ["list_thelook_categories"])


if __name__ == "__main__":
    run_checks()
