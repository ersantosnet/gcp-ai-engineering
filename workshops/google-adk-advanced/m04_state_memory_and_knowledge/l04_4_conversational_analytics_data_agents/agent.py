# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l04_4: Read-only Conversational Analytics over TheLook via ADK `DataAgentToolset`."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.tools.data_agent import DataAgentToolset
from google.adk.tools.data_agent.config import DataAgentToolConfig

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
DATA_AGENT_REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"

readonly_data_agent_config = DataAgentToolConfig(
    max_query_result_rows=50,
    enable_data_agent_modification=False,
    location=DATA_AGENT_REGION,
)

thelook_data_agent_toolset = DataAgentToolset(
    data_agent_tool_config=readonly_data_agent_config,
)

root_agent = LlmAgent(
    name="thelook_conversational_analyst",
    model=MODEL_ID,
    description="TheLook read-only Conversational Analytics agent backed by BigQuery Data Agents.",
    instruction=(
        "ROLE:THELOOK_DATA_AGENT_ANALYST Answer business questions about TheLook revenue, categories, "
        "and orders using your read-only DataAgentToolset tools (list_accessible_data_agents, "
        "get_data_agent_info, ask_data_agent). Always target the configured GOOGLE_CLOUD_PROJECT as "
        "billing projectId rather than bigquery-public-data."
    ),
    tools=[thelook_data_agent_toolset],
)
