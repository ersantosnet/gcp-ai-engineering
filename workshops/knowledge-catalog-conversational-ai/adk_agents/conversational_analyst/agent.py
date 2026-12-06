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
"""Read-only Conversational Analyst pairing `DataAgentToolset` with `BigQueryToolset`."""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.adk.integrations.bigquery import BigQueryToolset
from google.adk.integrations.bigquery.config import BigQueryToolConfig, WriteMode
from google.adk.tools.data_agent import DataAgentToolConfig, DataAgentToolset
from kc_ai_lab.catalog_ops import HOSTED_MCP_ENDPOINTS
from kc_ai_lab.config import DEFAULT_GEMINI_MODEL


def list_hosted_mcp_endpoints() -> dict[str, list[str]]:
    """Return the 3 official hosted Knowledge Catalog & Lineage Remote MCP endpoints (15 unique tools)."""
    return {endpoint: list(tools) for endpoint, tools in HOSTED_MCP_ENDPOINTS.items()}


data_agent_toolset = DataAgentToolset(
    data_agent_tool_config=DataAgentToolConfig(enable_data_agent_modification=False)
)

bigquery_toolset = BigQueryToolset(
    bigquery_tool_config=BigQueryToolConfig(write_mode=WriteMode.BLOCKED)
)

root_agent = LlmAgent(
    name="conversational_analyst",
    model=DEFAULT_GEMINI_MODEL,
    description="Answers governed analytics questions via read-only DataAgentToolset and BigQueryToolset.",
    instruction=(
        "Prefer published Conversational Analytics Data Agents (DataAgentToolset, strictly read-only "
        "with enable_data_agent_modification=False) and read-only BigQueryToolset (WriteMode.BLOCKED). "
        "Route BigQuery and Looker through DataChatService.Chat (v1); never route them to QueryData. "
        "Cite Business Glossary definitions and verified table FQNs in every answer."
    ),
    tools=[data_agent_toolset, bigquery_toolset, list_hosted_mcp_endpoints],
)
