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
"""Exercise stub for Lesson l02_2: Expose an ADK Agent via `to_mcp_server`."""

from __future__ import annotations

from typing import Any


def build_thelook_mcp_server(agent: Any, server_name: str = "thelook_order_analyst") -> Any:
    """Wrap an ADK `BaseAgent` as a FastMCP server using `google.adk.tools.mcp_tool.to_mcp_server`.

    Must pass `name=server_name` and a non-empty `instructions` string describing the agent.
    """
    raise NotImplementedError(
        "TODO: Implement build_thelook_mcp_server(agent, server_name) using to_mcp_server."
    )


def run_checks() -> None:
    """Verify `list_tools()` exposes the single named agent tool with non-empty description."""
    build_thelook_mcp_server(None)


if __name__ == "__main__":
    run_checks()
