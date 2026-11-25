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
"""Exercise for Lesson l01_4: Build a 3-way RoutingMap with DEFAULT_ROUTE fallback."""

from __future__ import annotations

from google.adk.events import Event
from google.adk.workflow import Workflow


def route_return_rate(node_input: str) -> Event:
    """Emit route='critical', 'warning', or 'info' (unmapped -> DEFAULT_ROUTE).

    TODO:
      Return an `Event(output=..., route=..., state={"return_tier": ...})`.
    """
    raise NotImplementedError("TODO: Implement route_return_rate emitting route labels.")


def build_return_routing_workflow() -> Workflow:
    """Build a Workflow wiring route_return_rate into critical, warning, and DEFAULT_ROUTE handlers.

    TODO:
      Use `DEFAULT_ROUTE` in the RoutingMap dict so `"info"` falls back cleanly.
    """
    raise NotImplementedError("TODO: Return a 3-way RoutingMap Workflow with DEFAULT_ROUTE.")


def run_checks() -> None:
    """Verify the 3-way RoutingMap workflow."""
    wf = build_return_routing_workflow()
    assert isinstance(wf, Workflow), f"Expected Workflow, got {type(wf)}"
    print("Exercise checks passed!")


if __name__ == "__main__":
    run_checks()
