# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Exercise stub for Lesson l06_2: Building valid ADK 2.15 MCP AppBridge UiWidgets."""

from __future__ import annotations

from typing import Any

from google.adk.events.ui_widget import UiWidget


def build_mcp_ui_widget(
    widget_id: str,
    resource_uri: str,
    tool_name: str,
    tool_args: dict[str, Any],
) -> UiWidget:
    """Create a validated ADK 2.15 `UiWidget` with `provider='mcp'` and `ui://` resource URI.

    TODO:
      1. Validate `widget_id.strip()` and `tool_name.strip()` are non-empty (raise `ValueError`).
      2. Require `resource_uri.strip().startswith("ui://")` (raise `ValueError` otherwise).
      3. Return `UiWidget(id=..., provider="mcp", payload={"resource_uri": ..., "tool": {"name": ...}, "tool_args": dict(tool_args)})`.
    """
    raise NotImplementedError("TODO: Implement build_mcp_ui_widget in l06_2/exercise.py")


def run_checks() -> None:
    w = build_mcp_ui_widget("kpi-1", "ui://thelook/kpi-card", "render_thelook_kpi_widget", {"category": "Jeans"})
    assert w.provider == "mcp" and w.payload["resource_uri"] == "ui://thelook/kpi-card"


if __name__ == "__main__":
    run_checks()
