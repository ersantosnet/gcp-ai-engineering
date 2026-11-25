# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l07_1: TheLook agent under evaluation via ADK 2.15 AgentEvaluator."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.models import Gemini

DEFAULT_MODEL = os.getenv("GEMINI_MODEL", "").strip() or "gemini-3.8-flash"
MODEL_LOCATION = os.getenv("GEMINI_MODEL_LOCATION", "").strip() or "global"

THELOOK_KPIS: dict[str, dict[str, Any]] = {
    "outerwear & coats": {"category": "Outerwear & Coats", "orders": 1420, "revenue_usd": 184250.0},
    "jeans": {"category": "Jeans", "orders": 1190, "revenue_usd": 128410.5},
    "sweaters": {"category": "Sweaters", "orders": 980, "revenue_usd": 94120.25},
}


def get_thelook_category_kpis(category: str) -> dict[str, Any]:
    """Return deterministic TheLook revenue and order KPIs for a product category."""
    key = category.strip().lower()
    return dict(THELOOK_KPIS.get(key, THELOOK_KPIS["outerwear & coats"]))


def check_return_threshold(amount_usd: float) -> dict[str, Any]:
    """Check whether a TheLook refund amount requires supervisor confirmation (>= $500)."""
    requires_supervisor = float(amount_usd) >= 500.0
    return {
        "amount_usd": float(amount_usd),
        "threshold_usd": 500.0,
        "requires_supervisor_approval": requires_supervisor,
        "policy_id": "TL-RET-2026",
    }


root_agent = LlmAgent(
    name="thelook_eval_target_agent",
    model=Gemini(model=DEFAULT_MODEL, client_kwargs={"location": MODEL_LOCATION}),
    description="TheLook KPI and return-policy agent evaluated via ADK 2.15 AgentEvaluator.",
    instruction=(
        "ROLE:THELOOK_EVAL_TARGET Call get_thelook_category_kpis for revenue/order questions and "
        "check_return_threshold for refund approval questions. Answer clearly with exact numbers and policy IDs."
    ),
    tools=[get_thelook_category_kpis, check_return_threshold],
)
