# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l04_4: EventActions (skip_summarization, escalate) and atomic state_delta commits."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.tools.tool_context import ToolContext

MODEL_ID = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
_CATEGORY_METRICS: dict[str, dict[str, Any]] = {
    "Outerwear & Coats": {"orders": 1420, "revenue_usd": 184250.0, "return_rate_pct": 8.4},
    "Jeans": {"orders": 1190, "revenue_usd": 128410.5, "return_rate_pct": 6.1},
    "Sweaters": {"orders": 980, "revenue_usd": 94120.25, "return_rate_pct": 7.2},
}


def fetch_raw_kpi_snapshot(category: str, tool_context: ToolContext) -> dict[str, Any]:
    """Return raw structured KPI JSON and skip the second summarization LLM call."""
    metrics = _CATEGORY_METRICS.get(category, _CATEGORY_METRICS["Outerwear & Coats"])
    tool_context.actions.skip_summarization = True
    tool_context.state["last_kpi_category"] = category
    tool_context.state["raw_snapshot_delivered"] = True
    return {
        "category": category,
        "orders": metrics["orders"],
        "revenue_usd": metrics["revenue_usd"],
        "return_rate_pct": metrics["return_rate_pct"],
        "skip_summarization": True,
    }


def escalate_kpi_anomaly(
    metric_name: str, drop_pct: float, tool_context: ToolContext
) -> dict[str, Any]:
    """Emit EventActions.escalate=True and persist anomaly details in session state."""
    tool_context.actions.escalate = True
    tool_context.state["anomaly_escalated"] = True
    tool_context.state["escalated_metric"] = metric_name
    return {
        "status": "ESCALATED",
        "metric": metric_name,
        "drop_pct": float(drop_pct),
    }


root_agent = LlmAgent(
    name="thelook_event_actions_agent",
    model=MODEL_ID,
    description="TheLook KPI agent demonstrating EventActions and state_delta propagation.",
    instruction=(
        "ROLE:EVENT_ACTIONS_ANALYST Use fetch_raw_kpi_snapshot when asked for raw KPI JSON "
        "and escalate_kpi_anomaly when a severe KPI drop is reported. When asked to confirm "
        "state, summarize the category stored in session state."
    ),
    tools=[fetch_raw_kpi_snapshot, escalate_kpi_anomaly],
)
