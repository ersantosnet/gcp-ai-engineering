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
"""Comparing public Google Search grounding and enterprise Vertex AI Search grounding."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool, VertexAiSearchTool, google_search

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
PROJECT_ID = os.getenv("GOOGLE_CLOUD_PROJECT") or "my-project-id"
SEARCH_LOCATION = os.getenv("THELOOK_SEARCH_LOCATION", "global")
DATA_STORE_NAME = (
    os.getenv("VERTEX_AI_SEARCH_DATA_STORE_ID")
    or os.getenv("THELOOK_SEARCH_DATA_STORE_ID")
    or "thelook-policies-ds"
)
DATA_STORE_PATH = (
    f"projects/{PROJECT_ID}/locations/{SEARCH_LOCATION}"
    f"/collections/default_collection/dataStores/{DATA_STORE_NAME}"
)

web_search_agent = LlmAgent(
    name="thelook_web_researcher",
    model=DEFAULT_MODEL,
    description="Grounds answers in live public web results using Google Search.",
    instruction=(
        "ROLE:WEB_SEARCH. Use Google Search to gather concise public e-commerce "
        "return-rate benchmarks and cite sources."
    ),
    tools=[google_search],
)

policy_search_agent = LlmAgent(
    name="thelook_policy_researcher",
    model=DEFAULT_MODEL,
    description="Grounds answers in internal TheLook policy documents via Vertex AI Search.",
    instruction=(
        "ROLE:POLICY_SEARCH. Use Vertex AI Search over the TheLook policy data store "
        "to cite exact return-window, supervisor-approval, and SLA rules."
    ),
    tools=[VertexAiSearchTool(data_store_id=DATA_STORE_PATH, max_results=5)],
)

root_agent = LlmAgent(
    name="thelook_grounding_coordinator",
    model=DEFAULT_MODEL,
    description="Compares public web benchmarks with internal TheLook policies.",
    instruction=(
        "ROLE:GROUNDING_COORDINATOR. Call `thelook_web_researcher` for public apparel "
        "benchmarks and `thelook_policy_researcher` for internal TheLook rules, then "
        "compare both sources clearly."
    ),
    tools=[
        AgentTool(agent=web_search_agent, include_plugins=False),
        AgentTool(agent=policy_search_agent, include_plugins=False),
    ],
)
