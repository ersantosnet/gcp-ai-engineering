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
"""TheLook analyst connected to a local FastMCP stdio server via camelCase McpToolset."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from google.adk.agents import LlmAgent
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from mcp import StdioServerParameters

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
SERVER_SCRIPT = Path(__file__).resolve().parent / "server.py"

toolset = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command=sys.executable,
            args=["-B", str(SERVER_SCRIPT)],
        ),
        timeout=15.0,
    )
)

root_agent = LlmAgent(
    name="thelook_stdio_mcp_analyst",
    model=DEFAULT_MODEL,
    description="TheLook analyst querying local catalog benchmarks over MCP stdio.",
    instruction=(
        "You are the TheLook catalog benchmark analyst connected to a local FastMCP "
        "stdio server. Call `list_thelook_categories` or `get_category_benchmark` to "
        "retrieve exact margin targets and return-rate SLAs before replying."
    ),
    tools=[toolset],
)
