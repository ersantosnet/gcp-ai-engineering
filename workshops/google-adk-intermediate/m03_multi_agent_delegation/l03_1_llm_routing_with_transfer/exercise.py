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
"""Exercise for Lesson l03_1: Add a 3rd specialist (inventory_specialist) with peer-transfer guard."""

from __future__ import annotations

from google.adk.agents import LlmAgent


def build_three_specialist_coordinator() -> LlmAgent:
    """Build a coordinator with 3 sub-agents including `inventory_specialist`.

    TODO:
      1. Define `inventory_specialist` with a clear `description`, `disallow_transfer_to_peers=True`,
         and a deterministic stock lookup tool.
      2. Attach fresh BigQuery, Policy, and Inventory specialists in `sub_agents=[...]`.
      3. Return the root coordinator `LlmAgent`.
    """
    raise NotImplementedError("TODO: Build 3-specialist coordinator with inventory_specialist.")


def run_checks() -> None:
    """Verify the 3-specialist coordinator."""
    coord = build_three_specialist_coordinator()
    assert isinstance(coord, LlmAgent), f"Expected LlmAgent, got {type(coord)}"
    print("Exercise checks passed!")


if __name__ == "__main__":
    run_checks()
