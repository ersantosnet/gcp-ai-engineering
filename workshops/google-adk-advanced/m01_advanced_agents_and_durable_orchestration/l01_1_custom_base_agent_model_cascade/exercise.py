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
"""Exercise stub for Lesson l01_1: Budget-Aware BaseAgent Model Cascade."""

from __future__ import annotations

from typing import Any


def build_budget_aware_cascade(max_tier: str = "pro") -> Any:
    """Build a custom `BaseAgent` cascade that stops escalating once `max_tier` is reached.

    Supported `max_tier` values: `"lite"`, `"flash"`, or `"pro"`.
    When `max_tier="flash"`, a `"ESCALATE_PRO"` response from the Flash tier MUST be
    capped at Flash (emitting `state_delta={"selected_tier": "flash", "capped": True}`)
    instead of invoking the Pro tier (`gemini-4-argon`).
    """
    raise NotImplementedError(
        "TODO: Implement build_budget_aware_cascade(max_tier='pro') subclassing BaseAgent."
    )


def run_checks() -> None:
    """Verify the budget-aware cascade ceiling behavior."""
    build_budget_aware_cascade(max_tier="flash")


if __name__ == "__main__":
    run_checks()
