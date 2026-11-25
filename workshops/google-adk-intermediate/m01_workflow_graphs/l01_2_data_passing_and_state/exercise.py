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
"""Exercise for Lesson l01_2: Propagate a currency state key via parameter_binding='state'."""

from __future__ import annotations

from google.adk.agents.context import Context
from google.adk.events import Event
from google.adk.workflow import Workflow, node


def normalize_with_currency(node_input: str, ctx: Context) -> Event:
    """Parse `target_region`, `metric_window`, and `currency` ('USD' for US else 'EUR').

    TODO:
      Return an `Event` setting `state={"target_region": ..., "metric_window": ..., "currency": ...}`.
    """
    raise NotImplementedError("TODO: Populate target_region, metric_window, and currency in state.")


@node(parameter_binding="state")
def format_currency_brief(
    target_region: str, metric_window: str, currency: str, kpi_draft: str
) -> Event:
    """Format `[REGION | WINDOW | CURRENCY] <kpi_draft>` using state parameter binding.

    TODO:
      Return an `Event` with `content`, `output`, and `state={"final_brief": ...}`.
    """
    raise NotImplementedError("TODO: Format brief binding target_region, metric_window, currency, and kpi_draft.")


def build_currency_workflow() -> Workflow:
    """Build a 3-node Workflow chaining normalize_with_currency -> drafter -> format_currency_brief."""
    raise NotImplementedError("TODO: Construct and return the 3-node currency Workflow.")


def run_checks() -> None:
    """Run local assertions against the student implementation."""
    wf = build_currency_workflow()
    assert isinstance(wf, Workflow), f"Expected Workflow, got {type(wf)}"
    print("Exercise checks passed!")


if __name__ == "__main__":
    run_checks()
