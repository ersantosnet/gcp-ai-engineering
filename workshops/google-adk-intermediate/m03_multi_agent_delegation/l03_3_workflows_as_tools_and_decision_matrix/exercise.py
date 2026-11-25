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
"""Exercise for Lesson l03_3: Wrap a typed 2-step Workflow inside LlmAgent(tools=[...])."""

from __future__ import annotations

from google.adk.agents import LlmAgent
from pydantic import BaseModel


class RegionMetricInput(BaseModel):
    """Input schema for the wrapped NodeTool workflow."""

    region: str


def build_node_tool_orchestrator() -> LlmAgent:
    """Build an LlmAgent wrapping a 2-step Workflow (input_schema=RegionMetricInput) in tools=[...].

    TODO:
      1. Define a deterministic node `fetch_region_snapshot(node_input: RegionMetricInput) -> dict`.
      2. Define a 2-step `Workflow(name="region_snapshot_workflow", input_schema=RegionMetricInput, ...)`
         chaining `fetch_region_snapshot` into an `LlmAgent` writer.
      3. Pass the `Workflow` directly in `LlmAgent(tools=[wf])` so ADK wraps it as `NodeTool`.
    """
    raise NotImplementedError("TODO: Wrap a 2-step Workflow directly inside LlmAgent(tools=[...]).")


def run_checks() -> None:
    """Verify the NodeTool orchestrator."""
    orch = build_node_tool_orchestrator()
    assert isinstance(orch, LlmAgent), f"Expected LlmAgent, got {type(orch)}"
    assert type(orch.tools[0]).__name__ == "NodeTool"
    print("Exercise checks passed!")


if __name__ == "__main__":
    run_checks()
