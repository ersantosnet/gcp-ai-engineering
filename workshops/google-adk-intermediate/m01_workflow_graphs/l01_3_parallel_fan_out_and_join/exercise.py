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
"""Exercise for Lesson l01_3: Build a 2-branch tuple fan-out into JoinNode with output_schema."""

from __future__ import annotations

from google.adk.workflow import Workflow
from pydantic import BaseModel


class TwoBranchMetric(BaseModel):
    """Structured branch output contract."""

    branch_name: str
    value: str


def build_two_branch_join_workflow() -> Workflow:
    """Build a 2-branch parallel Workflow using tuple fan-out into JoinNode.

    TODO:
      1. Define two LlmAgent branches (`branch_sales`, `branch_returns`) with
         `output_schema=TwoBranchMetric` and distinct `output_key` values.
      2. Add a `JoinNode(name="join_two_branches")` synchronizing both branches.
      3. Wire `edges=[("START", (branch_sales, branch_returns), join_two_branches)]`
         with `max_concurrency=2`.
    """
    raise NotImplementedError("TODO: Return a 2-branch tuple fan-out Workflow with JoinNode.")


def run_checks() -> None:
    """Verify the 2-branch JoinNode workflow."""
    wf = build_two_branch_join_workflow()
    assert isinstance(wf, Workflow), f"Expected Workflow, got {type(wf)}"
    print("Exercise checks passed!")


if __name__ == "__main__":
    run_checks()
