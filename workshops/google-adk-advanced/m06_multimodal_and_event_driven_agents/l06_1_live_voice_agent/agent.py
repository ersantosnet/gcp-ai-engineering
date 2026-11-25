# Copyright 2026 Eri Santos (https://www.linkedin.com/in/eri-santos-mba-pmp-71a24b14/)
# SPDX-License-Identifier: Apache-2.0
# Licensed under the Apache License, Version 2.0
"""Lesson l06_1: Bidirectional Live Voice TheLook KPI agent (`gemini-3.8-live` in us-central1)."""

from __future__ import annotations

import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.models import Gemini

LIVE_MODEL_ID = os.getenv("GEMINI_LIVE_MODEL", "").strip() or "gemini-3.8-live"
LIVE_REGION = (os.getenv("GOOGLE_CLOUD_REGION") or os.getenv("ADK_LAB_REGION") or "").strip() or "us-central1"

THELOOK_LIVE_KPIS: dict[str, dict[str, Any]] = {
    "outerwear & coats": {"category": "Outerwear & Coats", "orders": 1420, "revenue_usd": 184250.0, "margin_pct": 44.5},
    "jeans": {"category": "Jeans", "orders": 1190, "revenue_usd": 128410.5, "margin_pct": 41.2},
    "sweaters": {"category": "Sweaters", "orders": 980, "revenue_usd": 94120.25, "margin_pct": 39.8},
}


def get_thelook_live_kpi(category: str = "Outerwear & Coats") -> dict[str, Any]:
    """Return concise spoken-friendly TheLook KPI metrics for a product category."""
    key = category.strip().lower()
    row = THELOOK_LIVE_KPIS.get(key, THELOOK_LIVE_KPIS["outerwear & coats"])
    return {
        "category": row["category"],
        "orders": row["orders"],
        "revenue_usd": row["revenue_usd"],
        "margin_pct": row["margin_pct"],
        "voice_summary": f"{row['category']} reached ${row['revenue_usd']:,.2f} across {row['orders']} orders.",
    }


root_agent = LlmAgent(
    name="thelook_live_voice_agent",
    model=Gemini(model=LIVE_MODEL_ID, client_kwargs={"location": LIVE_REGION}),
    description="TheLook real-time voice operations assistant streaming 16 kHz PCM audio via Gemini Live API.",
    instruction=(
        "ROLE:THELOOK_LIVE_VOICE_AGENT Respond concisely in spoken-friendly sentences. "
        "Call get_thelook_live_kpi when an operations leader asks about category revenue or order counts."
    ),
    tools=[get_thelook_live_kpi],
)
