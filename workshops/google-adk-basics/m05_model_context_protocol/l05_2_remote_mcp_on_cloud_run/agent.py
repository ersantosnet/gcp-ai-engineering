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
"""TheLook analyst connecting to a Streamable HTTP MCP server with Cloud Run ID-token auth."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
MCP_HTTP_URL = os.getenv("MCP_HTTP_URL", "http://127.0.0.1:8081/mcp")


def cloud_run_id_token_headers(readonly_context: ReadonlyContext) -> dict[str, str]:
    """Attach an OIDC ID token for HTTPS Cloud Run endpoints or a session header locally."""
    if MCP_HTTP_URL.startswith("https://"):
        from google.auth.transport.requests import Request
        from google.oauth2 import id_token

        audience = MCP_HTTP_URL.removesuffix("/mcp")
        token = id_token.fetch_id_token(Request(), audience)
        return {"Authorization": f"Bearer {token}"}
    return {"X-ADK-Session-Id": readonly_context.session.id}


toolset = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url=MCP_HTTP_URL,
        timeout=15.0,
    ),
    header_provider=cloud_run_id_token_headers,
)

root_agent = LlmAgent(
    name="thelook_cloud_run_mcp_analyst",
    model=DEFAULT_MODEL,
    description="TheLook analyst calling a remote Streamable HTTP MCP endpoint.",
    instruction=(
        "You are the TheLook regional KPI analyst connected over Streamable HTTP MCP.\n"
        "Call the remote MCP tool to retrieve regional revenue summaries and report "
        "completed order volume and top categories clearly."
    ),
    tools=[toolset],
)
