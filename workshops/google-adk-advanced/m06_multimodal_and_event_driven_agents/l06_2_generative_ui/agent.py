# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l06_2: Generative UI rendering via ADK 2.15 UiWidget (`provider='mcp'`)."""

from __future__ import annotations

import os
import re
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.events.ui_widget import UiWidget
from google.adk.tools.tool_context import ToolContext

MODEL_ID = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
KPI_DATA: dict[str, dict[str, Any]] = {
    "outerwear & coats": {"category": "Outerwear & Coats", "orders": 1420, "revenue_usd": 184250.0, "margin_pct": 44.5},
    "jeans": {"category": "Jeans", "orders": 1190, "revenue_usd": 128410.5, "margin_pct": 41.2},
    "sweaters": {"category": "Sweaters", "orders": 980, "revenue_usd": 94120.25, "margin_pct": 39.8},
}


def render_thelook_kpi_widget(category: str, tool_context: ToolContext) -> dict[str, Any]:
    """Emit an ADK 2.15 MCP AppBridge UiWidget (`ui://thelook/kpi-card`) for a TheLook category."""
    key = category.strip().lower()
    metrics = KPI_DATA.get(key, KPI_DATA["outerwear & coats"])
    slug = re.sub(r"[^a-z0-9]+", "-", metrics["category"].lower()).strip("-")
    widget = UiWidget(
        id=f"thelook-kpi-{slug}",
        provider="mcp",
        payload={
            "resource_uri": "ui://thelook/kpi-card",
            "tool": {
                "name": "render_thelook_kpi_widget",
                "description": "Render interactive TheLook category KPI card in ADK Web AppBridge.",
            },
            "tool_args": {"category": metrics["category"]},
            "metrics": metrics,
        },
    )
    tool_context.render_ui_widget(widget)
    tool_context.state["last_rendered_widget_id"] = widget.id
    return {"widget_id": widget.id, "provider": widget.provider, "metrics": metrics}


# Note: When an external MCP server declares `_meta.ui.resourceUri = "ui://..."` on a tool,
# ADK 2.15 `McpTool` automatically attaches the matching `UiWidget(provider="mcp")` to the event.
root_agent = LlmAgent(
    name="thelook_generative_ui_agent",
    model=MODEL_ID,
    description="TheLook analytics agent emitting MCP AppBridge UiWidget cards rendered in adk web.",
    instruction=(
        "ROLE:THELOOK_GENERATIVE_UI_AGENT Call render_thelook_kpi_widget when asked to visualize "
        "category KPIs, then summarize the key revenue and margin metrics concisely."
    ),
    tools=[render_thelook_kpi_widget],
)
