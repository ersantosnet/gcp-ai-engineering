# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for l04_4_event_actions_and_state_deltas."""

from __future__ import annotations

from typing import Any

from google.adk.tools.tool_context import ToolContext


def export_category_json(category: str, tool_context: ToolContext) -> dict[str, Any]:
    """Return a structured category KPI payload with `skip_summarization=True` and state deltas.

    Requirements:
      1. Set `tool_context.actions.skip_summarization = True`.
      2. Write `tool_context.state["exported_category"] = category` and
         `tool_context.state["export_count"] = int(tool_context.state.get("export_count", 0)) + 1`.
      3. Return `{"category": category, "status": "EXPORTED", "skip_summarization": True}`.
    """
    raise NotImplementedError("TODO: Implement export_category_json(category, tool_context).")


def run_checks() -> None:
    """Verify learner EventActions tool."""
    export_category_json("Jeans", None)  # type: ignore[arg-type]


if __name__ == "__main__":
    run_checks()
