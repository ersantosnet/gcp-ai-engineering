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
"""FastMCP entrypoint exposing the TheLook Order Triage ADK agent via `to_mcp_server`."""

from __future__ import annotations

import argparse
import os
from collections.abc import Sequence

from google.adk.tools.mcp_tool import to_mcp_server

if __package__:
    from .agent import root_agent
else:
    from agent import root_agent

mcp_server = to_mcp_server(
    root_agent,
    name="thelook_order_analyst",
    instructions="Delegate TheLook order lookup and return-anomaly triage queries to this ADK agent.",
)


def main(argv: Sequence[str] | None = None) -> int:
    """Serve the ADK agent over MCP `stdio` (local) or `streamable-http` (loopback / Cloud Run)."""
    parser = argparse.ArgumentParser(description="Run TheLook ADK agent as an MCP server.")
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http"),
        default="stdio",
        help="MCP transport protocol (default: stdio).",
    )
    parser.add_argument(
        "--host",
        default=os.getenv("MCP_HOST", "").strip() or "127.0.0.1",
        help="Bind host for streamable-http (default: 127.0.0.1).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("PORT", "").strip() or "8082"),
        help="Bind port for streamable-http (default: 8082).",
    )
    args = parser.parse_args(argv)
    if args.transport == "streamable-http":
        mcp_server.settings.host = args.host
        mcp_server.settings.port = args.port
        mcp_server.settings.stateless_http = True
    mcp_server.run(transport=args.transport)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
