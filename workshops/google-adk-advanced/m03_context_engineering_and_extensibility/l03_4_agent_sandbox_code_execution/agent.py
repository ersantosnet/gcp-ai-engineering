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
"""Lesson l03_4: Isolated AgentEngineSandboxCodeExecutor (Preview) & CloudRunSandboxCodeExecutor."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.code_executors.agent_engine_sandbox_code_executor import (
    AgentEngineSandboxCodeExecutor,
)
from google.adk.integrations.cloud_run import CloudRunSandboxCodeExecutor

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"


def get_thelook_extract_sample() -> dict[str, Any]:
    """Return a bounded TheLook category order-price extract for isolated Python analysis."""
    return {
        "dataset": "bigquery-public-data.thelook_ecommerce",
        "categories": {
            "Outerwear & Coats": [98.0, 129.5, 129.5, 164.0, 215.0],
            "Jeans": [58.0, 74.0, 74.0, 89.5, 112.0],
        },
        "currency": "USD",
    }


def build_cloud_run_sandbox_executor(
    timeout_seconds: int = 300,
    allow_egress: bool = False,
) -> CloudRunSandboxCodeExecutor:
    """Create a stateless Cloud Run container-local code execution sandbox."""
    return CloudRunSandboxCodeExecutor(
        timeout_seconds=timeout_seconds,
        allow_egress=allow_egress,
    )


# Omit static `sandbox_resource_name` so ADK provisions isolated per-session sandboxes cleanly.
sandbox_executor = AgentEngineSandboxCodeExecutor(
    agent_engine_resource_name=(os.getenv("AGENT_ENGINE_RESOURCE_NAME") or "").strip() or None,
)

root_agent = LlmAgent(
    name="thelook_sandbox_analyst",
    model=MODEL_ID,
    description="Runs isolated Python percentile analytics on TheLook extracts inside Agent Sandbox.",
    instruction=(
        "Call `get_thelook_extract_sample` to fetch the TheLook category order prices, compute "
        "median order values for Outerwear & Coats and Jeans inside the isolated sandbox, and report concisely."
    ),
    code_executor=sandbox_executor,
    tools=[get_thelook_extract_sample],
)
