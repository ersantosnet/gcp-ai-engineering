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
"""Exercise for Lesson l02_1: Build a 3-worker bounded parallel_worker fan-out over 6 items."""

from __future__ import annotations

from google.adk.workflow import Workflow


def build_six_item_worker_workflow() -> Workflow:
    """Build a dynamic Workflow with @node(rerun_on_resume=True) fanning out 6 items with cap=3.

    TODO:
      1. Create an async `@node(parallel_worker=True, max_parallel_workers=3)` worker that
         tracks active/peak concurrency, awaits `asyncio.sleep(0.02)`, and returns a dict with `item`.
      2. Create an async `@node(rerun_on_resume=True)` dispatcher invoking
         `await ctx.run_node(worker, node_input=items)` over 6 categories and writing
         `ordered_items` and `peak_workers` into `state`.
      3. Return the `Workflow`.
    """
    raise NotImplementedError("TODO: Implement 3-worker bounded dynamic fan-out over 6 items.")


def run_checks() -> None:
    """Verify the 3-worker dynamic fan-out Workflow."""
    wf = build_six_item_worker_workflow()
    assert isinstance(wf, Workflow), f"Expected Workflow, got {type(wf)}"
    print("Exercise checks passed!")


if __name__ == "__main__":
    run_checks()
