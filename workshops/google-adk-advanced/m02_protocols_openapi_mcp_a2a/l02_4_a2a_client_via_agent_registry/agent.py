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
"""Lesson l02_4: RemoteA2aAgent coordinator with lazy Google Cloud AgentRegistry resolution."""

from __future__ import annotations

import os

from google.adk.agents import LlmAgent
from google.adk.agents.remote_a2a_agent import RemoteA2aAgent
from google.adk.integrations.agent_registry import AgentRegistry

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
DEFAULT_A2A_CARD_URL = (
    os.getenv("A2A_AGENT_CARD_URL", "").strip()
    or "http://127.0.0.1:8001/.well-known/agent-card.json"
)

remote_fx_specialist = RemoteA2aAgent(
    name="thelook_fx_specialist",
    agent_card=DEFAULT_A2A_CARD_URL,
    description="Remote A2A FX conversion specialist for TheLook regional revenue.",
)


def build_registry_coordinator(
    project_id: str,
    location: str,
    agent_resource_name: str,
) -> LlmAgent:
    """Resolve a remote A2A specialist dynamically via Google Cloud Agent Registry at runtime."""
    registry = AgentRegistry(project_id=project_id, location=location)
    remote_agent = registry.get_remote_a2a_agent(agent_resource_name)
    return LlmAgent(
        name="thelook_global_revenue_coordinator",
        model=MODEL_ID,
        description="Coordinates TheLook global revenue analysis and delegates FX conversion over A2A.",
        instruction=(
            "Answer TheLook global revenue questions and delegate regional FX conversions "
            "to the registered A2A specialist."
        ),
        sub_agents=[remote_agent],
    )


root_agent = LlmAgent(
    name="thelook_global_revenue_coordinator",
    model=MODEL_ID,
    description="Coordinates TheLook global revenue reporting and delegates FX conversions to `thelook_fx_specialist`.",
    instruction=(
        "Answer TheLook revenue questions and delegate currency conversions to `thelook_fx_specialist`. "
        "Include the Agent Registry URN context and converted currency figure concisely."
    ),
    sub_agents=[remote_fx_specialist],
)
