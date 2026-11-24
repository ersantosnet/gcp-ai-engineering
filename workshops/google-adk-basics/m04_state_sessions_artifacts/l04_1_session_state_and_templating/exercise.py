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
"""Lesson l04_1 Exercise — Scoped State Persistence and Optional `{key?}` Templating."""

from __future__ import annotations

from typing import Any

from google.adk.tools import ToolContext


def update_kpi_watchlist(metric: str, tool_context: ToolContext) -> dict[str, str]:
    """TODO 1: Store `metric` across session, user:, app:, and temp: state scopes.

    Requirements:
      - `tool_context.state["active_metric"] = metric`
      - `tool_context.state["user:watchlist_metric"] = metric`
      - `tool_context.state["app:kpi_catalog"] = "thelook_ecommerce"`
      - `tool_context.state["temp:last_metric_check"] = metric`
      - Return `{"status": "saved", "metric": metric}`
    """
    raise NotImplementedError("TODO 1: Implement update_kpi_watchlist across all four ADK state scopes.")


def verify_cross_session_persistence() -> dict[str, Any]:
    """TODO 2: Run an LlmAgent using `update_kpi_watchlist` across two sessions.

    Requirements:
      - Use `{user_name?}` and `{active_metric?}` in the agent instruction.
      - Run Turn 1 in Session 1, re-fetch Session 1 via `get_session()`, confirm `temp:` was discarded.
      - Create Session 2 for the same `user_id` and confirm `user:watchlist_metric` and
        `app:kpi_catalog` survive while session-only `active_metric` does not leak.
    """
    raise NotImplementedError("TODO 2: Implement verify_cross_session_persistence().")


def run_checks() -> None:
    """Execute exercise assertions (raises NotImplementedError until implemented)."""
    result = verify_cross_session_persistence()
    assert result["user_scope_persisted"] is True
    assert result["temp_scope_discarded"] is True


if __name__ == "__main__":
    run_checks()
