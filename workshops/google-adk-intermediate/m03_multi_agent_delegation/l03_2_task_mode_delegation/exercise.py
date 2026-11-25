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
"""Exercise for Lesson l03_2: Build a mode='task' leaf worker `kpi_threshold_worker`."""

from __future__ import annotations

from google.adk.agents import LlmAgent
from pydantic import BaseModel


class ThresholdCheckInput(BaseModel):
    """Typed task input contract."""

    category: str
    return_rate_pct: float


class ThresholdCheckOutput(BaseModel):
    """Typed finish_task completion contract."""

    status: str
    breached: bool
    action: str


def build_threshold_task_coordinator() -> LlmAgent:
    """Build a coordinator delegating to leaf `mode='task'` worker `kpi_threshold_worker`.

    TODO:
      1. Define `kpi_threshold_worker` with `mode="task"`, `input_schema=ThresholdCheckInput`,
         `output_schema=ThresholdCheckOutput`, `disallow_transfer_to_parent=True`,
         `disallow_transfer_to_peers=True`.
      2. Attach it to a coordinator `LlmAgent(sub_agents=[kpi_threshold_worker])`.
      3. Return the coordinator.
    """
    raise NotImplementedError("TODO: Build coordinator with leaf mode='task' kpi_threshold_worker.")


def run_checks() -> None:
    """Verify the mode='task' coordinator and leaf worker."""
    coord = build_threshold_task_coordinator()
    assert isinstance(coord, LlmAgent), f"Expected LlmAgent, got {type(coord)}"
    print("Exercise checks passed!")


if __name__ == "__main__":
    run_checks()
