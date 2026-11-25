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
"""Exercise for Lesson l01_5: Build a tightened dry-run SQL self-correction loop."""

from __future__ import annotations

from google.adk.workflow import Workflow


def build_tight_budget_loop(max_bytes: int = 20_000_000) -> Workflow:
    """Build a cyclic SQL refinement Workflow enforcing a tighter `max_bytes` dry-run budget.

    TODO:
      1. Define `drafter` (`output_key="current_sql"`), `critic` (checking `max_bytes` and
         emitting `route="revise"` or `route="approved"`), `refiner` (MUST also set
         `output_key="current_sql"`), and a terminal `publisher` node.
      2. Wire the cyclic edges with a hard cap (`max_attempts = 3`) and return the `Workflow`.
    """
    raise NotImplementedError("TODO: Build cyclic SQL refinement Workflow with tightened dry-run cap.")


def run_checks() -> None:
    """Verify the tightened cyclic refinement Workflow."""
    wf = build_tight_budget_loop(max_bytes=20_000_000)
    assert isinstance(wf, Workflow), f"Expected Workflow, got {type(wf)}"
    print("Exercise checks passed!")


if __name__ == "__main__":
    run_checks()
