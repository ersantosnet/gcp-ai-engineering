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
"""Exercise for Lesson l01_1: Extend the sequential Workflow with a Markdown header node."""

from __future__ import annotations

from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import Workflow


def format_markdown_header(node_input: str, ctx: Context) -> Event:
    """Wrap `ctx.state['kpi_brief']` with a `# TheLook Daily KPI Brief` header.

    TODO:
      1. Read `brief = str(ctx.state.get("kpi_brief", node_input))`.
      2. Prefix with `"# TheLook Daily KPI Brief\\n\\n"`.
      3. Return an `Event` with both `content` (`types.Content`) and `output`,
         storing `"formatted_brief"` in `state`.
    """
    raise NotImplementedError("TODO: Implement format_markdown_header returning formatted_brief.")


def build_three_stage_workflow() -> Workflow:
    """Build a 3-stage sequential Workflow: START -> extract_thelook_kpis -> narrate_kpi_brief -> format_markdown_header.

    TODO:
      Import `extract_thelook_kpis` and `narrate_kpi_brief` from `agent` and return
      a `Workflow` chaining all three nodes in order.
    """
    raise NotImplementedError("TODO: Return a 3-node sequential Workflow.")


def run_checks() -> None:
    """Verify the 3-stage sequential Workflow implementation."""
    wf = build_three_stage_workflow()
    assert isinstance(wf, Workflow), f"Expected Workflow, got {type(wf)}"
    print("Exercise checks passed!")


if __name__ == "__main__":
    run_checks()
