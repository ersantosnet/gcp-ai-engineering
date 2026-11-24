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
"""TheLook analyst connected to Google Cloud's Managed BigQuery MCP server (read-only)."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
BILLING_PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "<your-gcp-project-id>")
BIGQUERY_MCP_URL = "https://bigquery.googleapis.com/mcp"
READONLY_BQ_MCP_TOOLS: list[str] = [
    "list_dataset_ids",
    "get_dataset_info",
    "list_table_ids",
    "get_table_info",
    "execute_sql_readonly",
]


def gcp_mcp_auth_headers(readonly_context: ReadonlyContext) -> dict[str, str]:
    """Attach ADC OAuth bearer token and quota project header for Google Cloud Managed MCP."""
    _ = readonly_context
    import google.auth
    from google.auth.transport.requests import Request

    creds, detected_project = google.auth.default(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )
    creds.refresh(Request())
    project_id = os.getenv("GOOGLE_CLOUD_PROJECT") or detected_project or ""
    return {
        "Authorization": f"Bearer {creds.token}",
        "x-goog-user-project": project_id,
    }


bigquery_mcp_toolset = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url=BIGQUERY_MCP_URL,
        timeout=30.0,
    ),
    header_provider=gcp_mcp_auth_headers,
    tool_filter=READONLY_BQ_MCP_TOOLS,
)

root_agent = LlmAgent(
    name="thelook_managed_bq_mcp_analyst",
    model=DEFAULT_MODEL,
    description="Read-only TheLook analyst using Google Cloud's Managed BigQuery MCP endpoint.",
    instruction=(
        "You are the TheLook analyst connected to Google Cloud's managed BigQuery MCP server.\n"
        "Query only `bigquery-public-data.thelook_ecommerce` using read-only MCP tools "
        "(`list_table_ids`, `get_table_info`, `execute_sql_readonly`) and keep queries concise "
        "with `LIMIT 5`.\n"
        f"Always pass `projectId=\"{BILLING_PROJECT}\"` to `execute_sql_readonly` "
        "(never `bigquery-public-data`)."
    ),
    tools=[bigquery_mcp_toolset],
)
