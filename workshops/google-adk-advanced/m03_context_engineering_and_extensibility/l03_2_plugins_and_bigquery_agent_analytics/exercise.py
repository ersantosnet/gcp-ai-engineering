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
"""Exercise stub for Lesson l03_2: Custom LatencyBudgetPlugin on App(plugins=[...])."""

from __future__ import annotations

from google.adk.plugins import BasePlugin


class LatencyBudgetPlugin(BasePlugin):
    """Track per-tool execution latency (ms) and record calls exceeding `threshold_ms`.

    Implement `before_tool_callback` and `after_tool_callback` recording durations in
    `self.durations_ms: list[tuple[str, float]]` and appending tool names exceeding
    `self.threshold_ms` to `self.slow_tools: list[str]`.
    """

    def __init__(self, threshold_ms: float = 5.0, name: str = "latency_budget_plugin") -> None:
        super().__init__(name=name)
        self.threshold_ms = threshold_ms
        raise NotImplementedError(
            "TODO: Implement LatencyBudgetPlugin(threshold_ms=...) with before_tool_callback and after_tool_callback."
        )


def run_checks() -> None:
    """Verify plugin execution order and slow-tool detection inside App(plugins=[...])."""
    LatencyBudgetPlugin(threshold_ms=5.0)


if __name__ == "__main__":
    run_checks()
